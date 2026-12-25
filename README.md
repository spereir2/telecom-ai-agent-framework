# telecom-ai-agent-framework

Local-LLM agentic framework for telecom **service provisioning** workflows. Anchor use case: broadband (FTTH) activation, aligned to TMF641/TMF640.

> **Status:** M2 complete (`v0.2.0-m2`). M1 proved a 7B local model reliably emits TMF-aligned `ServiceOrder` JSON; M2 adds a grounded hybrid-RAG knowledge base (`kb-ingest` / `kb-ask` / `kb-show`) with verified citations over TMF641, TMF640, a product catalogue, and provisioning SOPs. Tool calling, multi-step workflows, NETCONF, and multi-agent orchestration land in M3+.

## Why local-only

No API keys, no hosted models, no per-token costs, no Docker required — run native Ollama (Apple Silicon Metal GPU on macOS, or systemd on headless Ubuntu Linux) and `make up && make smoke` reproduces every result.

## Quickstart

### 1. Install native Ollama

- **macOS (Apple Silicon / Intel):**
  ```bash
  brew install ollama
  ```
- **Headless Ubuntu Linux (VPS / server):**
  ```bash
  curl -fsSL https://ollama.com/install.sh | sh
  ```

### 2. Install the project and start Ollama

```bash
git clone https://github.com/spereir2/telecom-ai-agent-framework.git
cd telecom-ai-agent-framework

# Option A: pip
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

# Option B: uv (when installed)
# uv sync --extra dev

# Start native Ollama and pull the default model (qwen2.5:7b)
make up
make doctor

# Smoke test (M1)
make smoke
```

> **Configuration (env vars / `.env`):** Override defaults with `TELECOM_AI_OLLAMA_HOST` (default `http://localhost:11434`, e.g. to point at a remote VPS), `TELECOM_AI_OLLAMA_MODEL` (`qwen2.5:7b`), `TELECOM_AI_OLLAMA_NUM_CTX` (`8192`), or `TELECOM_AI_REQUEST_TIMEOUT_SECONDS` (`300`).

Expected output is a JSON `ServiceOrder` for the canonical example:

```bash
nl-order "I'd like 500Mbps FTTH for 12 Baker Street, London W1U 6TS, account holder Jane Doe, jane@example.com"
```

## Run the eval harness

```bash
make eval                          # default model
make eval OLLAMA_MODEL=llama3.1:8b
```

Results land in `evals/results/<model>_<timestamp>.json`. The harness reports schema-validity %, field-accuracy %, and p50/p95 latency.

### Acceptance bar (M1)
- ≥ **90%** schema validity
- ≥ **75%** field accuracy
- on the 10-case `evals/dataset/orders_v1.jsonl`

## Architecture

- **M1 (Structured Order Intake):** [docs/architecture-m1.md](docs/architecture-m1.md)
- **M2 (Knowledge Base / Hybrid RAG):** [docs/architecture-m2.md](docs/architecture-m2.md)

## Knowledge base (M2)

Build the local ChromaDB + BM25 index over `corpus/` (TMF641/TMF640 excerpts, NexFibre product catalogue, and provisioning SOPs) and query it with verified citations:

```bash
# 1. Ingest corpus/ -> ./.chroma/ (ChromaDB + bm25_index.pkl)
make ingest

# 2. Ask grounded questions (--mode=hybrid|bm25|dense, -k 5)
kb-ask "What fields must a TMF641 ServiceOrder include?"

# 3. Inspect any cited chunk directly
kb-show tmf/tmf641-service-ordering.md#2
```

### Sample `kb-ask` transcript (`qwen2.5:7b`, hybrid, `k=5`)

```text
$ kb-ask "What fields must a TMF641 ServiceOrder include?"
A TMF641 ServiceOrder for new residential FTTH service must include the
following fields:

- `category` with the value set to 'Broadband'
- `externalId` containing the CRM order reference
- `relatedParty` with at least one entry for the role 'Customer' and the CRM
  customer ID
- `serviceOrderItem` with at least one item, each containing an `id`, `action`,
  `service` with `serviceType`, `place` with `uprn`, and `serviceCharacteristic`
  (e.g., downloadSpeed, uploadSpeed, technologyType, serviceProfile,
  contractTermMonths).

Citations:
  - [tmf/tmf641-service-ordering.md#2]
  - [sops/new-ftth-residential.md#0]
```

### Run the Q&A eval harness

```bash
make eval-qa                                                    # full 20-case eval + LLM judge
python -m evals.qa_runner --model qwen2.5:7b --mode hybrid      # explicit model/mode
python -m evals.qa_runner --retrieval-only --mode bm25          # fast retrieval ablation
```

### M2 Eval Results (`evals/dataset/qa_v1.jsonl`, 20 cases)

**Retrieval ablation (`all-MiniLM-L6-v2` + `BM25Okapi` + RRF, `rrf_k=60`):**

| Mode | Hit-rate @1 | Hit-rate @3 | Hit-rate @5 |
|---|---:|---:|---:|
| `dense` (MiniLM only) | 30.0% | 70.0% | 80.0% |
| `bm25` (lexical only) | 50.0% | 80.0% | 95.0% |
| `hybrid` (RRF) | 50.0% | **80.0%** | **90.0%** |

**End-to-end Q&A (`hybrid`, `k=5`, `num_ctx=8192`, Apple Silicon Metal GPU):**

| Model | Hit-rate @3 | Citation validity | Keyword overlap | LLM judge correct | Latency p50 / p95 |
|---|---:|---:|---:|---:|---:|
| `qwen2.5:7b` (default) | 80.0% | 95.0% | 65.5% | **85.0%** | 57.4s / 64.4s |

*Acceptance bar (M2): ≥ **80%** hit-rate@3 and ≥ **70%** answer correctness — met by `qwen2.5:7b`.*

## Roadmap

| # | Milestone | Status |
|---|---|---|
| M1 | Foundation: Local LLM + Structured Outputs | Done (`v0.1.0-m1`) |
| M2 | Knowledge Base: RAG over Provisioning Specs | Done (`v0.2.0-m2`) |
| M3 | Single-Tool Agent | Next |
| M4 | Workflow Decomposition with LangGraph | Pending |
| M5 | Network Device Interaction (Simulated NETCONF/YANG) | Pending |
| M6 | Multi-Agent Orchestration | Pending |
| M7 | Observability + Evaluation | Pending |
| M8 | Packaging & Demo | Pending |

## Development

```bash
make ci      # ruff + mypy + pytest
make fmt     # ruff format
make test    # pytest only
```

Pre-commit hooks: `pre-commit install` (run automatically by `make install`).

## License

[MIT](LICENSE)
