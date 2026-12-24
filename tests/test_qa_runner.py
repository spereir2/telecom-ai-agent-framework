from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from evals.qa_runner import hit_at_k, keyword_overlap_score, run_qa_eval

from telecom_ai.llm.ollama_client import OllamaClient
from telecom_ai.rag.retriever import HybridRetriever, RetrievedChunk, RetrieverMode


class _FakeRetriever(HybridRetriever):
    def __init__(self, mapping: dict[str, list[RetrievedChunk]]) -> None:
        self._mapping = mapping

    def retrieve(
        self,
        query: str,
        k: int = 5,
        mode: RetrieverMode | str = RetrieverMode.hybrid,
    ) -> list[RetrievedChunk]:
        return self._mapping.get(query, [])[:k]


def _make_dataset(tmp_path: Path) -> Path:
    cases = [
        {
            "id": "case-1",
            "question": "Q1?",
            "expected_chunk_ids": ["doc.md#0"],
            "expected_answer_keywords": ["serviceOrderItem", "relatedParty"],
            "notes": "hit at rank 1",
        },
        {
            "id": "case-2",
            "question": "Q2?",
            "expected_chunk_ids": ["doc.md#2"],
            "expected_answer_keywords": ["static", "IPv4"],
            "notes": "hit at rank 3",
        },
    ]
    path = tmp_path / "qa_mini.jsonl"
    path.write_text("\n".join(json.dumps(c) for c in cases) + "\n", encoding="utf-8")
    return path


def _chunks() -> dict[str, list[RetrievedChunk]]:
    c0 = RetrievedChunk("doc.md#0", "Requires serviceOrderItem and relatedParty.", 0.9, "doc.md")
    c1 = RetrievedChunk("doc.md#1", "Unrelated text.", 0.5, "doc.md")
    c2 = RetrievedChunk("doc.md#2", "Business FTTH requires static IPv4.", 0.4, "doc.md")
    return {
        "Q1?": [c0, c1, c2],
        "Q2?": [c0, c1, c2],
    }


def _mock_client(monkeypatch: pytest.MonkeyPatch, payloads: list[dict[str, Any]]) -> OllamaClient:
    iterator = iter(payloads)

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"content": json.dumps(next(iterator))}})

    transport = httpx.MockTransport(handler)
    original_init = httpx.AsyncClient.__init__

    def patched_init(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        kwargs["transport"] = transport
        original_init(self, *args, **kwargs)

    monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)
    return OllamaClient(host="http://test", model="test-model")


def test_hit_at_k_and_keyword_overlap_helpers() -> None:
    ids = ["a#0", "b#0", "c#0", "d#0"]
    assert hit_at_k(ids, ["a#0"], 1) is True
    assert hit_at_k(ids, ["c#0"], 1) is False
    assert hit_at_k(ids, ["c#0"], 3) is True
    assert hit_at_k(ids, ["z#0"], 5) is False

    assert (
        keyword_overlap_score("TMF641 requires ServiceOrderItem", ["serviceOrderItem", "UPRN"])
        == 0.5
    )
    assert keyword_overlap_score("anything", []) == 1.0


async def test_run_qa_eval_retrieval_only(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset = _make_dataset(tmp_path)
    retriever = _FakeRetriever(_chunks())
    client = _mock_client(monkeypatch, [])

    summary = await run_qa_eval(
        model="test-model",
        mode=RetrieverMode.hybrid,
        dataset_path=dataset,
        retrieval_only=True,
        retriever=retriever,
        client=client,
    )

    assert summary["n_cases"] == 2
    assert summary["hit_rate_at_1_pct"] == 50.0
    assert summary["hit_rate_at_3_pct"] == 100.0
    assert summary["hit_rate_at_5_pct"] == 100.0
    assert summary["judge_enabled"] is False
    assert "judge_correctness_pct" not in summary


async def test_run_qa_eval_with_qa_and_llm_judge(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset = _make_dataset(tmp_path)
    retriever = _FakeRetriever(_chunks())
    client = _mock_client(
        monkeypatch,
        [
            # Case 1 QA + judge
            {
                "text": "Needs serviceOrderItem and relatedParty [doc.md#0].",
                "citations": ["doc.md#0"],
            },
            {"correct": True, "rationale": "Covers both required fields accurately."},
            # Case 2 QA + judge
            {"text": "Requires static allocation [doc.md#2].", "citations": ["doc.md#2"]},
            {"correct": False, "rationale": "Missed IPv4 detail."},
        ],
    )

    summary = await run_qa_eval(
        model="test-model",
        mode=RetrieverMode.hybrid,
        dataset_path=dataset,
        use_judge=True,
        retriever=retriever,
        client=client,
    )

    assert summary["citation_validity_pct"] == 100.0
    # Case 1 matched 2/2 (1.0), Case 2 matched 1/2 (0.5) -> mean 75.0%.
    assert summary["keyword_overlap_pct"] == 75.0
    assert summary["judge_correctness_pct"] == 50.0
    assert summary["cases"][0]["judge_correct"] is True
    assert summary["cases"][1]["judge_rationale"] == "Missed IPv4 detail."


async def test_run_qa_eval_without_judge_skips_judge_calls(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    dataset = _make_dataset(tmp_path)
    retriever = _FakeRetriever(_chunks())
    client = _mock_client(
        monkeypatch,
        [
            {"text": "serviceOrderItem relatedParty [doc.md#0]", "citations": ["doc.md#0"]},
            {"text": "static IPv4 [doc.md#2]", "citations": ["doc.md#2"]},
        ],
    )

    summary = await run_qa_eval(
        model="test-model",
        mode=RetrieverMode.bm25,
        dataset_path=dataset,
        use_judge=False,
        retriever=retriever,
        client=client,
    )

    assert summary["judge_enabled"] is False
    assert "judge_correctness_pct" not in summary
    assert summary["keyword_overlap_pct"] == 100.0
