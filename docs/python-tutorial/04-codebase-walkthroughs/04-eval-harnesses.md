# Walkthrough: M1 and M2 eval harnesses

Evals reuse production helpers. This tour follows `make eval` and `make eval-qa`.

## M1: `python -m evals.runner --model qwen2.5:7b`

### Entry

```125:130:evals/runner.py
def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    args = parser.parse_args()

    summary = asyncio.run(run(args.model))
```

`if __name__ == "__main__"` makes `python -m evals.runner` work. The Makefile passes `$(OLLAMA_MODEL)`.

### Load cases and score each one

```86:89:evals/runner.py
async def run(model: str) -> dict[str, Any]:
    client = OllamaClient(model=model)
    cases = [json.loads(line) for line in DATASET.read_text().splitlines() if line.strip()]
    results = [await _run_case(client, c) for c in cases]
```

`DATASET` is `evals/dataset/orders_v1.jsonl`, resolved via `Path(__file__)`.

`_run_case`:

1. Starts `time.perf_counter()`.
2. Calls `coerce_to_model(ServiceOrder, system=SYSTEM_PROMPT, user=build_user_prompt(case["input"]), client=client)` — the same path as `nl-order`.
3. On success, `_score_fields(order.model_dump(mode="json"), case["expected"])`.
4. On `StructuredOutputError`, records `schema_valid=False`.

### Aggregate and write

`run` computes schema-validity %, field-accuracy %, and p50/p95 latency, then `main` writes `evals/results/<model>_<timestamp>.json` and prints a summary.

Concept chapter: [../03-advanced/08-evaluation-harnesses.md](../03-advanced/08-evaluation-harnesses.md).

## M2: `python -m evals.qa_runner --model qwen2.5:7b --mode hybrid`

### Entry and flags

`evals/qa_runner.py` `main` parses `--model`, `--mode`, `-k`, `--chroma`, `--dataset`, `--embedding-model`, `--no-judge`, and `--retrieval-only`, then `asyncio.run(run_qa_eval(...))`.

### Load retriever and cases

```222:233:evals/qa_runner.py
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
```

Tests inject `retriever=` and `client=` so this function can run offline. The CLI uses disk indexes and a real client.

### Per-case flow

`_run_case`:

1. `retriever.retrieve(question, k=max(k, 5), mode=mode)`.
2. Compute `hit_at_1`, `hit_at_3`, `hit_at_5` against `expected_chunk_ids`.
3. If `retrieval_only`, return without Ollama.
4. Otherwise `generate_cited_answer(question, retrieved[:k], client=client)`.
5. Score `keyword_overlap_score`.
6. Optionally `judge_answer(...)`.
7. On `StructuredOutputError` or `OllamaError`, record the error and mark citations invalid.

### Aggregate

`run_qa_eval` averages hit-rates, citation validity, keyword overlap, and judge correctness, then `main` writes `evals/results/qa_<model>_<mode>_<timestamp>.json`.

Fast ablation (no LLM):

```bash
python -m evals.qa_runner --retrieval-only --mode bm25
```

## Alignment with CI

`tests/test_qa_dataset.py` runs in ordinary `pytest` (no Ollama). It re-chunks `corpus/` and checks that every gold id and keyword in `qa_v1.jsonl` still matches. That keeps the eval dataset honest when the chunker or corpus changes.

The GitHub `eval` workflow runs only the M1 runner, and only when dispatched manually, because it must pull a model into an Ollama service container.

## Files touched

| Harness | Files |
|---|---|
| M1 | `evals/runner.py`, `evals/dataset/orders_v1.jsonl`, `telecom_ai.cli` helpers (`SYSTEM_PROMPT`, `build_user_prompt`, `coerce_to_model`, `ServiceOrder`) |
| M2 | `evals/qa_runner.py`, `evals/dataset/qa_v1.jsonl`, `HybridRetriever`, `generate_cited_answer`, `coerce_to_model` |

## Try this

Read one M1 JSONL line and one M2 JSONL line. List the keys of each object and say which production function consumes each key.

Hints: [../exercises.md](../exercises.md#04-walkthroughs04-eval-harnesses).

## Further reading

- [../../../evals/README.md](../../../evals/README.md)
- [../../../README.md](../../../README.md)
- Back to [walkthroughs home](README.md)
