from __future__ import annotations

import argparse
import asyncio
import json
import time
from collections.abc import Collection, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from telecom_ai.config import settings
from telecom_ai.llm.ollama_client import OllamaClient, OllamaError
from telecom_ai.llm.structured import StructuredOutputError, coerce_to_model
from telecom_ai.rag.qa import generate_cited_answer
from telecom_ai.rag.retriever import HybridRetriever, RetrievedChunk, RetrieverMode

DATASET = Path(__file__).parent / "dataset" / "qa_v1.jsonl"
RESULTS_DIR = Path(__file__).parent / "results"
DEFAULT_CHROMA = Path(".chroma")

JUDGE_SYSTEM_PROMPT = """You are a strict evaluator grading a telecom provisioning Q&A answer against reference context and expected key facts.

Rules:
- Mark "correct": true ONLY if the candidate answer is factually consistent with the reference context and covers the key expected points accurately.
- Mark "correct": false if the answer is wrong, misses critical required facts, contradicts the reference context, or claims it cannot answer when the reference context contains the answer.
- Output ONLY a single JSON object matching {"correct": true|false, "rationale": "<1-2 concise sentences>"}.
"""


class JudgeVerdict(BaseModel):
    correct: bool
    rationale: str


@dataclass
class QACaseResult:
    case_id: str
    question: str
    retrieved_ids: list[str]
    hit_at_1: bool
    hit_at_3: bool
    hit_at_5: bool
    answer_text: str | None
    citations: list[str]
    citations_valid: bool
    keyword_overlap: float | None
    judge_correct: bool | None
    judge_rationale: str | None
    latency_ms: float
    error: str | None


def hit_at_k(retrieved_ids: Sequence[str], expected_ids: Collection[str], k: int) -> bool:
    """Return True if any expected chunk ID appears within the top-k retrieved IDs."""
    expected = set(expected_ids)
    return any(cid in expected for cid in retrieved_ids[:k])


def keyword_overlap_score(answer_text: str, expected_keywords: Sequence[str]) -> float:
    """Return fraction of expected keywords appearing case-insensitively in ``answer_text``."""
    if not expected_keywords:
        return 1.0
    lowered = answer_text.lower()
    matched = sum(1 for kw in expected_keywords if kw.lower() in lowered)
    return matched / len(expected_keywords)


def build_judge_user_prompt(
    question: str,
    answer_text: str,
    expected_keywords: Sequence[str],
    reference_chunks: Sequence[RetrievedChunk],
) -> str:
    context = "\n\n".join(f"[{chunk.id}]\n{chunk.text}" for chunk in reference_chunks)
    keywords_str = ", ".join(expected_keywords)
    return (
        f"Question: {question}\n\n"
        f"Expected key facts / terms: {keywords_str}\n\n"
        f"Reference context:\n{context}\n\n"
        f"Candidate answer:\n{answer_text}\n\n"
        "Grade the candidate answer as JSON."
    )


async def judge_answer(
    question: str,
    answer_text: str,
    expected_keywords: Sequence[str],
    reference_chunks: Sequence[RetrievedChunk],
    client: OllamaClient,
) -> JudgeVerdict:
    return await coerce_to_model(
        JudgeVerdict,
        system=JUDGE_SYSTEM_PROMPT,
        user=build_judge_user_prompt(question, answer_text, expected_keywords, reference_chunks),
        client=client,
    )


async def _run_case(
    case: dict[str, Any],
    retriever: HybridRetriever,
    *,
    k: int,
    mode: RetrieverMode,
    client: OllamaClient | None,
    use_judge: bool,
    retrieval_only: bool,
) -> QACaseResult:
    started = time.perf_counter()
    question: str = case["question"]
    expected_ids: list[str] = case["expected_chunk_ids"]
    expected_keywords: list[str] = case["expected_answer_keywords"]

    fetch_k = max(k, 5)
    retrieved = retriever.retrieve(question, k=fetch_k, mode=mode)
    retrieved_ids = [chunk.id for chunk in retrieved]

    h1 = hit_at_k(retrieved_ids, expected_ids, 1)
    h3 = hit_at_k(retrieved_ids, expected_ids, 3)
    h5 = hit_at_k(retrieved_ids, expected_ids, 5)

    if retrieval_only:
        latency_ms = (time.perf_counter() - started) * 1000
        return QACaseResult(
            case_id=case["id"],
            question=question,
            retrieved_ids=retrieved_ids,
            hit_at_1=h1,
            hit_at_3=h3,
            hit_at_5=h5,
            answer_text=None,
            citations=[],
            citations_valid=False,
            keyword_overlap=None,
            judge_correct=None,
            judge_rationale=None,
            latency_ms=round(latency_ms, 1),
            error=None,
        )

    qa_chunks = retrieved[:k]
    try:
        answer = await generate_cited_answer(question, qa_chunks, client=client)
        kw_score = keyword_overlap_score(answer.text, expected_keywords)
        judge_correct: bool | None = None
        judge_rationale: str | None = None

        if use_judge:
            active_client = client or OllamaClient()
            verdict = await judge_answer(
                question,
                answer.text,
                expected_keywords,
                qa_chunks,
                active_client,
            )
            judge_correct = verdict.correct
            judge_rationale = verdict.rationale

        latency_ms = (time.perf_counter() - started) * 1000
        return QACaseResult(
            case_id=case["id"],
            question=question,
            retrieved_ids=retrieved_ids,
            hit_at_1=h1,
            hit_at_3=h3,
            hit_at_5=h5,
            answer_text=answer.text,
            citations=answer.citations,
            citations_valid=True,
            keyword_overlap=round(kw_score, 4),
            judge_correct=judge_correct,
            judge_rationale=judge_rationale,
            latency_ms=round(latency_ms, 1),
            error=None,
        )
    except (StructuredOutputError, OllamaError) as exc:
        latency_ms = (time.perf_counter() - started) * 1000
        return QACaseResult(
            case_id=case["id"],
            question=question,
            retrieved_ids=retrieved_ids,
            hit_at_1=h1,
            hit_at_3=h3,
            hit_at_5=h5,
            answer_text=None,
            citations=[],
            citations_valid=False,
            keyword_overlap=0.0,
            judge_correct=False if use_judge else None,
            judge_rationale=None,
            latency_ms=round(latency_ms, 1),
            error=str(exc),
        )


def _percentile(sorted_values: Sequence[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    idx = max(0, min(len(sorted_values) - 1, int(pct * len(sorted_values)) - 1))
    return float(sorted_values[idx])


async def run_qa_eval(
    *,
    model: str = settings.ollama_model,
    mode: RetrieverMode | str = RetrieverMode.hybrid,
    k: int = 5,
    dataset_path: Path = DATASET,
    chroma_path: Path = DEFAULT_CHROMA,
    embedding_model: str | None = None,
    use_judge: bool = True,
    retrieval_only: bool = False,
    retriever: HybridRetriever | None = None,
    client: OllamaClient | None = None,
) -> dict[str, Any]:
    resolved_mode = RetrieverMode(mode)
    active_retriever = retriever or HybridRetriever.from_disk(
        chroma_path=chroma_path,
        model_name=embedding_model,
    )
    active_client = client if client is not None else OllamaClient(model=model)

    cases = [
        json.loads(line)
        for line in dataset_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    results = [
        await _run_case(
            case,
            active_retriever,
            k=k,
            mode=resolved_mode,
            client=active_client,
            use_judge=use_judge,
            retrieval_only=retrieval_only,
        )
        for case in cases
    ]

    n = len(results)
    hit1_pct = 100.0 * sum(r.hit_at_1 for r in results) / n if n else 0.0
    hit3_pct = 100.0 * sum(r.hit_at_3 for r in results) / n if n else 0.0
    hit5_pct = 100.0 * sum(r.hit_at_5 for r in results) / n if n else 0.0

    latencies = sorted(r.latency_ms for r in results)
    p50 = latencies[len(latencies) // 2] if latencies else 0.0
    p95 = _percentile(latencies, 0.95)

    summary: dict[str, Any] = {
        "model": model,
        "mode": resolved_mode.value,
        "k": k,
        "judge_enabled": use_judge and not retrieval_only,
        "retrieval_only": retrieval_only,
        "timestamp": datetime.now(UTC).isoformat(),
        "n_cases": n,
        "hit_rate_at_1_pct": round(hit1_pct, 2),
        "hit_rate_at_3_pct": round(hit3_pct, 2),
        "hit_rate_at_5_pct": round(hit5_pct, 2),
        "latency_p50_ms": round(p50, 1),
        "latency_p95_ms": round(p95, 1),
    }

    if not retrieval_only:
        citation_valid_pct = 100.0 * sum(r.citations_valid for r in results) / n if n else 0.0
        kw_scores = [r.keyword_overlap for r in results if r.keyword_overlap is not None]
        kw_pct = 100.0 * sum(kw_scores) / len(kw_scores) if kw_scores else 0.0
        summary["citation_validity_pct"] = round(citation_valid_pct, 2)
        summary["keyword_overlap_pct"] = round(kw_pct, 2)
        if use_judge:
            judged = [r.judge_correct for r in results if r.judge_correct is not None]
            judge_pct = 100.0 * sum(bool(v) for v in judged) / len(judged) if judged else 0.0
            summary["judge_correctness_pct"] = round(judge_pct, 2)

    summary["cases"] = [asdict(r) for r in results]
    return summary


def _print_summary(summary: dict[str, Any]) -> None:
    print(f"\nModel:               {summary['model']}")
    print(f"Retriever mode:      {summary['mode']} (k={summary['k']})")
    print(f"Cases:               {summary['n_cases']}")
    print(
        f"Hit-rate @1/@3/@5:   {summary['hit_rate_at_1_pct']}% / "
        f"{summary['hit_rate_at_3_pct']}% / {summary['hit_rate_at_5_pct']}%"
    )
    if not summary["retrieval_only"]:
        print(f"Citation validity:   {summary['citation_validity_pct']}%")
        print(f"Keyword overlap:     {summary['keyword_overlap_pct']}%")
        if summary["judge_enabled"]:
            print(f"LLM judge correct:   {summary['judge_correctness_pct']}%")
    print(f"Latency p50/p95:     {summary['latency_p50_ms']} / {summary['latency_p95_ms']} ms")

    errors = [c for c in summary["cases"] if c["error"]]
    if errors:
        print(f"\nErrors ({len(errors)}):")
        for item in errors:
            print(f"  - {item['case_id']}: {item['error']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run M2 RAG Q&A evaluation harness.")
    parser.add_argument("--model", default=settings.ollama_model, help="Ollama model tag")
    parser.add_argument(
        "--mode",
        default=RetrieverMode.hybrid.value,
        choices=[m.value for m in RetrieverMode],
        help="Retriever mode (bm25 | dense | hybrid)",
    )
    parser.add_argument("-k", "--k", type=int, default=5, help="Top-k chunks passed to QA")
    parser.add_argument("--chroma", type=Path, default=DEFAULT_CHROMA, help="ChromaDB path")
    parser.add_argument("--dataset", type=Path, default=DATASET, help="Path to qa JSONL dataset")
    parser.add_argument("--embedding-model", default=None, help="Override embedding model")
    parser.add_argument(
        "--no-judge",
        action="store_true",
        help="Skip LLM-as-judge scoring (still computes hit-rate and keyword overlap)",
    )
    parser.add_argument(
        "--retrieval-only",
        action="store_true",
        help="Measure retrieval hit-rate@1/3/5 without calling Ollama",
    )
    args = parser.parse_args()

    summary = asyncio.run(
        run_qa_eval(
            model=args.model,
            mode=args.mode,
            k=args.k,
            dataset_path=args.dataset,
            chroma_path=args.chroma,
            embedding_model=args.embedding_model,
            use_judge=not args.no_judge,
            retrieval_only=args.retrieval_only,
        )
    )

    RESULTS_DIR.mkdir(exist_ok=True)
    safe_model = args.model.replace(":", "_")
    out = RESULTS_DIR / f"qa_{safe_model}_{args.mode}_{int(time.time())}.json"
    out.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    _print_summary(summary)
    print(f"\nFull results: {out}")


if __name__ == "__main__":
    main()
