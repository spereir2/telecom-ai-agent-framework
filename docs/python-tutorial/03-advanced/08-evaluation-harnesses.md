# Evaluation harnesses

Unit tests mock the model. **Evals** call the real pipeline (or retrieval alone) against a fixed dataset and write a JSON summary. This repository has two harnesses: M1 structured order intake, and M2 cited Q&A.

## M1: `evals/runner.py`

Dataset: `evals/dataset/orders_v1.jsonl` (10 natural-language orders with expected fields).

```71:76:evals/runner.py
        order = await coerce_to_model(
            ServiceOrder,
            system=SYSTEM_PROMPT,
            user=build_user_prompt(case["input"]),
            client=client,
        )
```

Each case reuses the same prompt builder and coercion loop as `nl-order`. Metrics:

- **Schema validity %** — share of cases that produced a `ServiceOrder` within the retry budget.
- **Field accuracy %** — exact match on a fixed list of nested fields (`SCORED_FIELDS`), case-insensitive for strings.
- **Latency p50 / p95** — wall-clock milliseconds per case, including retries.

Nested lookup walks a tuple path:

```43:49:evals/runner.py
def _get(obj: dict[str, Any], path: tuple[str, ...]) -> Any:
    cur: Any = obj
    for key in path:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(key)
    return cur
```

Only fields present in `expected` are scored. A `StructuredOutputError` marks the case invalid and scores zero matches.

Run: `make eval` or `python -m evals.runner --model qwen2.5:7b`. Results land in `evals/results/` (gitignored). Acceptance bar: ≥ 90% schema validity and ≥ 75% field accuracy.

## M2 retrieval metrics

```57:60:evals/qa_runner.py
def hit_at_k(retrieved_ids: Sequence[str], expected_ids: Collection[str], k: int) -> bool:
    """Return True if any expected chunk ID appears within the top-k retrieved IDs."""
    expected = set(expected_ids)
    return any(cid in expected for cid in retrieved_ids[:k])
```

Hit-rate@k is the percentage of questions for which at least one gold chunk id appears in the top k. The runner always retrieves `max(k, 5)` so it can report @1, @3, and @5 even when QA uses `k=5`.

`--retrieval-only` skips Ollama entirely. That is how the README ablation table (dense vs BM25 vs hybrid) was produced.

## Keyword overlap

```63:69:evals/qa_runner.py
def keyword_overlap_score(answer_text: str, expected_keywords: Sequence[str]) -> float:
    """Return fraction of expected keywords appearing case-insensitively in ``answer_text``."""
    if not expected_keywords:
        return 1.0
    lowered = answer_text.lower()
    matched = sum(1 for kw in expected_keywords if kw.lower() in lowered)
    return matched / len(expected_keywords)
```

This is a deterministic floor: did the answer mention the gold terms? It does not judge fluency. The alignment test `tests/test_qa_dataset.py` checks that every expected keyword actually appears in the gold chunks, so the dataset cannot demand a term the corpus never uses.

## LLM-as-judge

```89:101:evals/qa_runner.py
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
```

The judge is another structured-output call. `JudgeVerdict` has `correct: bool` and `rationale: str`. `--no-judge` skips this second model call. Citation validity is recorded as true when `generate_cited_answer` returns without error; a `CitationError` counts as invalid.

## Dataset alignment test

```17:21:tests/test_qa_dataset.py
    chunks_by_id = {
        chunk.id: chunk
        for path in discover_corpus_files(CORPUS_ROOT)
        for chunk in chunk_document(path, CORPUS_ROOT)
    }
```

CI re-chunks the live corpus and asserts that all 20 QA cases point at real ids. If someone edits a SOP and chunk boundaries move, this test fails until the dataset is updated.

## Offline eval tests

`tests/test_qa_runner.py` injects a fake retriever and a mock Ollama client. It checks hit-rate aggregation, keyword overlap, `--retrieval-only`, and judge scoring without a GPU.

## Percentiles

```202:206:evals/qa_runner.py
def _percentile(sorted_values: Sequence[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    idx = max(0, min(len(sorted_values) - 1, int(pct * len(sorted_values)) - 1))
    return float(sorted_values[idx])
```

Latencies are sorted ascending. The index formula picks a stable p95 for small `n` (20 QA cases).

## Try this

Open `evals/dataset/qa_v1.jsonl` and pick one line. Identify `expected_chunk_ids` and `expected_answer_keywords`. Then run `python -c` to chunk the corpus and print the gold chunk's headings.

Hints: [../exercises.md](../exercises.md#03-advanced08-evaluation-harnesses).

## Further reading

- [json — JSON encoder and decoder](https://docs.python.org/3/library/json.html)
- Eval notes: [../../../evals/README.md](../../../evals/README.md)
- Project README M2 results: [../../../README.md](../../../README.md)
- Next: [Dynamic models](09-dynamic-models.md)
