# Eval Harness

Measures how reliably a local LLM converts natural-language service orders into valid `ServiceOrder` JSON.

## Run

```bash
make up                 # ensure native ollama is running and model is pulled
make eval               # M1 structured-output eval (default: qwen2.5:7b)
make eval OLLAMA_MODEL=llama3.1:8b

make ingest             # build M2 RAG index (.chroma/)
make eval-qa            # M2 cited Q&A eval (hit-rate@1/3/5 + keyword overlap + LLM judge)
python -m evals.qa_runner --retrieval-only --mode hybrid
```

Results are written to `evals/results/<model>_<timestamp>.json` (gitignored).

## Metrics

- **Schema validity %** — share of cases whose response parsed into a `ServiceOrder` after the retry budget.
- **Field accuracy %** — fraction of expected fields (across all cases) that match the model output exactly (case-insensitive for strings).
- **Latency p50 / p95** — wall-clock per case, including retries.

## Adding cases

Append a JSONL line to `dataset/orders_v1.jsonl`:

```json
{"id": "unique-slug", "input": "natural language order", "expected": { ... ServiceOrder fields ... }}
```

Only fields present in `expected` are scored — omit fields you don't want to assert on.
