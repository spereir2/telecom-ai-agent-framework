# M2 Architecture — Knowledge Base: RAG over Provisioning Specs

> **Status:** complete (`v0.2.0-m2`), closes [issue #2](https://github.com/spereir2/telecom-ai-agent-framework/issues/2).
> All 11 tasks are implemented, verified by CI (63 unit tests), and validated end-to-end
> against native Ollama (`qwen2.5:7b`, `num_ctx=8192`).

## Task status

| # | Task | Status |
|---|---|---|
| 1 | Corpus & licensing (`corpus/`) | ✅ done |
| 2 | Dependencies + `rag/` package scaffolding | ✅ done |
| 3 | Markdown chunker (`chunker.py`) | ✅ done |
| 4 | Embeddings + Chroma store | ✅ done |
| 5 | BM25 index | ✅ done |
| 6 | Hybrid retriever (RRF) | ✅ done |
| 7 | QA chain (citations) | ✅ done |
| 8 | CLI (`kb-ingest` / `kb-ask` / `kb-show`) | ✅ done |
| 9 | Eval dataset (`qa_v1.jsonl`) | ✅ done |
| 10 | Eval runner | ✅ done |
| 11 | Docs + README + tag `v0.2.0-m2` | ✅ done |

## Pipeline

```mermaid
flowchart LR
    corpus[(corpus/*.md)] --> chunker["chunker.chunk_document()"]
    chunker --> chunks[["list[Chunk]"]]
    chunks --> embed["embeddings.Embedder"]
    chunks --> bm25["bm25_index.BM25Index"]
    embed --> store[("ChromaDB<br/>./.chroma/")]
    store --> retriever["retriever.HybridRetriever<br/>(Reciprocal Rank Fusion)"]
    bm25 --> retriever
    retriever --> qa["qa.answer_with_citations"]
    qa --> cli["kb-ask / kb-ingest / kb-show"]

    classDef done fill:#0e8a16,color:#fff,stroke:#0e8a16
    classDef pending fill:#eeeeee,color:#888888,stroke:#cccccc,stroke-dasharray: 4 3
    class corpus,chunker,chunks,embed,store,bm25,retriever,qa,cli done
```

## Components

| Component | Purpose | File | Status |
|---|---|---|---|
| `Chunk` | Dataclass: `id`, `text`, `source`, `headings`, `index` | `src/telecom_ai/rag/chunker.py` | ✅ |
| `chunk_document` | Splits one markdown file into overlapping, heading-tagged chunks | `src/telecom_ai/rag/chunker.py` | ✅ |
| `Embedder` | Batched `sentence-transformers/all-MiniLM-L6-v2` wrapper | `src/telecom_ai/rag/embeddings.py` | ✅ |
| `Store` | ChromaDB persistent collection wrapper | `src/telecom_ai/rag/store.py` | ✅ |
| `BM25Index` | Lexical index over the same chunks | `src/telecom_ai/rag/bm25_index.py` | ✅ |
| `HybridRetriever` | BM25 + dense fusion via RRF | `src/telecom_ai/rag/retriever.py` | ✅ |
| `qa` | Answer-with-citations prompt assembly | `src/telecom_ai/rag/qa.py` | ✅ |
| `kb-ingest` / `kb-ask` / `kb-show` | CLI entry points | `src/telecom_ai/rag/cli.py` | ✅ |

---

## Task 3 deep dive — the markdown chunker

### What it does

`chunk_document(path, corpus_root, max_tokens=512, overlap_tokens=64)` turns one
markdown file into a list of `Chunk` objects — the unit that gets embedded, indexed,
and eventually cited back to the user as `[filename#chunk-N]`. Each `Chunk` carries:

- `id` — deterministic, e.g. `tmf/tmf641-service-ordering.md#2` (`<rel_path>#<index>`)
- `text` — the chunk's raw markdown text
- `source` — the file's path relative to `corpus/`
- `headings` — the heading hierarchy active where the chunk starts, e.g.
  `["TMF641 Service Ordering Management API — Excerpts", "Resource: ServiceOrderItem"]`
- `index` — 0-based position within the file

### Algorithm

The implementation is two passes over the file, both O(n) in the number of lines:

**Pass 1 — `_lines_with_headings`.** Walk the file line by line, maintaining a stack
of `(level, title)` for the headings seen so far (a plain list used as a stack).
On every `#`…`######` line, pop any stack entries at the same or a deeper level,
then push the new heading — this is standard "pop siblings and descendants"
heading-tree bookkeeping, e.g.:

```
# Title            stack: [(1, Title)]
## Section A       stack: [(1, Title), (2, Section A)]
### Sub A1         stack: [(1, Title), (2, Section A), (3, Sub A1)]
## Section B       pops Sub A1 (level 3 ≥ 2) and Section A (level 2 ≥ 2)
                   stack: [(1, Title), (2, Section B)]
```

Every line — heading or body — is paired with a snapshot of the titles currently
on the stack, giving a `list[(line, headings)]` for the whole document.

**Pass 2 — greedy packing.** Walk that list, accumulating lines into a `buffer`
and a running word count (`_token_count` — see caveat below). When the next line
would push the buffer over `max_tokens`, the buffer is flushed as a `Chunk`
(`headings` = the heading stack of the buffer's *first* line), and the next
buffer is seeded with `_overlap_tail`: the longest trailing run of lines from the
flushed buffer whose word count fits within `overlap_tokens`. This is what gives
consecutive chunks their overlap — the same words that ended chunk *i* open
chunk *i+1*, so retrieval doesn't lose context at a chunk boundary.

A buffer is always allowed to accept at least one line even if that line alone
exceeds `max_tokens` (the overflow check only fires when the buffer is
non-empty) — so one oversized line (e.g. a huge table row) becomes its own
over-budget chunk instead of an infinite loop or a crash.

### Design decisions / tradeoffs

- **Token count is whitespace word-splitting, not a real tokenizer.** `corpus/README.md`
  already caveats its token estimates as "approximate (GPT-2 tokeniser)"; this
  chunker doesn't pull in a BPE tokenizer (would mean depending on `tiktoken` or
  loading a `transformers` tokenizer just to count words) and instead treats
  `len(line.split())` as the token count. Good enough for chunk-sizing on this
  corpus; not a faithful token count for cost/latency estimation elsewhere.
- **Line-based packing, not word-flattening.** An alternative design flattens the
  whole document into one word list and slides a fixed-size window across it.
  That's simpler but destroys markdown structure (tables, list items) mid-line.
  Packing whole lines keeps paragraphs and table rows intact in `chunk.text`,
  at the cost of chunks not landing on an exact word count.
- **Blank lines cost 0 tokens.** They pass the overlap-budget check for free,
  which mostly just preserves paragraph breaks (`\n\n`) across chunk boundaries
  — harmless, and chunk text is `.strip("\n")`-trimmed before being stored, so
  leading/trailing blank lines don't leak into the final `chunk.text`.

### Known limitation

`headings` is taken from the *first line in the buffer*, which — because of the
overlap mechanism — is sometimes a blank line carried over from the previous
chunk, snapshotted *before* a new heading on the next line was pushed onto the
stack. Concretely: the chunk whose text opens with `## Section B` can report
`headings == ["Title", "Section A"]` (the parent context at the moment the
carried-over blank line was captured) rather than `["Title", "Section B"]`. The
heading text itself is still correct and present in `chunk.text` — it's only the
`headings` *metadata* that can lag by one section on chunks that open exactly on
a heading line. Not fixed as part of task 3 since it doesn't affect the chunks
that matter for citation accuracy (body-text chunks correctly reflect their
enclosing section — verified in `test_heading_hierarchy_tracked`); worth
revisiting if `kb-ask` citations ever look off by one section.

### Tests (`tests/test_chunker.py`)

| Test | Verifies |
|---|---|
| `test_tiny_doc_single_chunk` | A doc under `max_tokens` produces exactly one chunk, correct id/index/headings |
| `test_no_headings_doc` | Multi-chunk split with no headings anywhere → `headings == []` throughout |
| `test_heading_hierarchy_tracked` | Push/pop stack behavior, including sibling sections correctly popping a deeper nested heading (`Sub A1` dropped when `Section B` starts) |
| `test_deterministic_ids_and_overlap` | Sequential `#0..#8` ids and exact word-level overlap between consecutive chunks, hand-verified against the packing algorithm |
| `test_oversized_single_line_does_not_crash` | A single line far exceeding `max_tokens` (a 51-token heading) still produces a valid chunk instead of crashing |
| `test_empty_document_yields_no_chunks` | Whitespace-only file → `[]` |
| `test_invalid_token_budgets_raise` | `max_tokens <= 0`, `overlap_tokens >= max_tokens`, and `overlap_tokens < 0` all raise `ValueError` |

### Verification performed

- `pytest tests/test_chunker.py` — 7/7 pass; full suite (`--ignore=tests/test_ollama_client.py`) 13/13 pass
- `ruff check .` — clean
- `mypy src/telecom_ai/rag/chunker.py tests/test_chunker.py` — clean
  (repo-wide `mypy` still fails on `structured.py`'s PEP 695 generic syntax under
  the local Python 3.11 `.venv` — pre-existing, unrelated to this task, confirmed
  via `git stash`)
- Ran `chunk_document` against every real file in `corpus/`: chunk counts range
  3–5 per file at the default 512/64 token budget, headings nest correctly
  (e.g. `TMF641 Service Ordering… → Resource: ServiceOrderItem`)

---

## Task 4 deep dive — embeddings & Chroma store

### What it does

- **`Embedder` (`src/telecom_ai/rag/embeddings.py`)** wraps
  `sentence-transformers/all-MiniLM-L6-v2` with batched `encode(texts, batch_size=64)`
  and `encode_one(text)`, returning plain `list[list[float]]` vectors. The model is
  loaded lazily on the first non-empty `encode` call so importing `telecom_ai.rag`
  (or running commands like `kb-show`) avoids paying PyTorch startup cost.
- **`Store` (`src/telecom_ai/rag/store.py`)** wraps a persistent ChromaDB
  collection (`telecom_kb`, stored in `./.chroma/`) configured with cosine distance
  (`hnsw:space: cosine`). It exposes `add()`, `query_dense()`, `get()`,
  `get_many()`, `count()`, and `reset()`.

### Design decisions

- **Normalized embeddings + cosine distance.** `Embedder` normalizes vectors by
  default (`normalize_embeddings=True`) and `Store` creates the HNSW index with
  `hnsw:space: cosine`, aligning retrieval geometry with MiniLM's training objective.
- **JSON-serialized `headings` metadata.** ChromaDB metadata compatibility across
  `chromadb>=0.5` (and empty `headings=[]` lists) requires scalar values, so
  `Chunk.headings` is serialized via `json.dumps` on upsert and parsed back in
  `_chunk_from_record`.
- **Safe `k` clamping & `reset()`.** `query_dense` returns `[]` on an empty store
  and clamps `n_results` to `min(k, count())` so small collections never fail.
  `reset()` drops and recreates the collection so `kb-ingest` leaves no stale
  chunk IDs when a corpus document shrinks.
- **Offline-fast unit tests (`tests/test_embeddings_store.py`).** `Embedder` tests
  monkeypatch `SentenceTransformer` to avoid network downloads in CI, while `Store`
  tests exercise real `chromadb.PersistentClient` persistence, reopen, upsert,
  reset, and dense ranking against `tmp_path`.

---

## Task 5 deep dive — BM25 index

### What it does

- **`tokenize(text)` (`src/telecom_ai/rag/bm25_index.py`)** lowercases and extracts
  alphanumeric runs (`re.findall(r"[a-z0-9]+", text.lower())`), splitting on
  whitespace and punctuation so telecom terms like `TMF641`, `500Mbps`, `SOP-PROV-002`,
  and `XGS-PON` match reliably across hyphen/space variations.
- **`BM25Index`** wraps `rank_bm25.BM25Okapi` over the exact same `Chunk` list
  ingested into ChromaDB, exposing `build()`, `query()`, `count()`, `save()`, and
  `load()` (default path `.chroma/bm25_index.pkl`).

### Design decisions

- **Headings indexed alongside chunk text.** `build()` tokenizes
  `[*chunk.headings, chunk.text]` so continuation chunks remain retrievable by
  their enclosing section heading even when the heading line fell in an earlier chunk.
- **Zero-score filtering + deterministic tie-breaking.** `query()` returns only
  chunks with strictly positive BM25 scores (`score > 0.0`), ordered by
  `(-score, corpus_index)`. Filtering zero-score chunks prevents unrelated documents
  from polluting Reciprocal Rank Fusion in Task 6.
- **Versioned pickle payload.** `save()` writes `{"version": 1, "chunk_ids": ..., "bm25": ...}`
  alongside ChromaDB in `.chroma/` so `kb-ingest` remains the single source of truth.

---

## Task 6 deep dive — hybrid retriever (RRF)

### What it does

- **`reciprocal_rank_fusion(rankings, rrf_k=60)` (`src/telecom_ai/rag/retriever.py`)**
  fuses arbitrary ranked lists of chunk IDs via $\sum_r \frac{1}{\text{rrf\_k} + \text{rank}_r}$,
  deduplicating within each list and breaking ties deterministically by first-seen order.
- **`HybridRetriever`** exposes `retrieve(query, k=5, mode="hybrid")` across all three
  ablation modes (`bm25`, `dense`, `hybrid`) plus `from_disk(chroma_path, bm25_path=None)`
  for CLI/eval loading.

### Design decisions

- **Consistent higher-is-better scores.** `dense` converts ChromaDB cosine distances to
  `1.0 - distance` so all three modes return higher scores for stronger matches.
- **Expanded candidate pool before fusion.** In `hybrid` mode, `retrieve()` fetches
  `max(k * 3, 20)` candidates from both BM25 and ChromaDB before applying RRF and
  truncating to `k`, ensuring strong consensus chunks outside the immediate top-`k` of
  one ranker still fuse cleanly.
- **Single-batch hydration & lazy embedding.** Hydrates final `RetrievedChunk`s in one
  `Store.get_many()` call, and skips `Embedder` completely in `bm25` mode.

---

## Task 7 deep dive — QA chain with citations

### What it does

- **`build_qa_user_prompt(question, chunks)` (`src/telecom_ai/rag/qa.py`)** formats
  retrieved chunks as numbered context blocks (`[1] id: <chunk_id>`, `source:`, optional
  `section:`) followed by the user question.
- **`validate_citations(answer, valid_ids)`** strips stray brackets/whitespace,
  deduplicates citations in order, and raises `CitationError` if any citation does not
  match a retrieved chunk ID.
- **`generate_cited_answer()` / `answer_with_citations()`** reuse M1's `coerce_to_model`
  with an `Answer { text, citations: list[str] }` schema bound to the retrieved ID set.

### Design decisions

- **Retry-integrated citation enforcement.** `_bound_answer_model(valid_ids)` attaches a
  Pydantic `@model_validator` that converts `CitationError` into `ValueError`, letting
  `coerce_to_model` automatically re-ask the 7B model with the exact offending IDs and
  allowed chunk ID list before raising `CitationError` if retries are exhausted.
- **No-context short-circuit.** If retrieval returns `[]`, `generate_cited_answer()`
  returns a grounded fallback message with `citations=[]` without invoking the LLM.
- **Two-tier entry point.** Separating `generate_cited_answer(question, chunks)` from
  `answer_with_citations(question, retriever)` lets the Task 10 eval runner retrieve once,
  score retrieval `hit-rate@k`, and feed those exact chunks into QA generation.

---

## Task 8 deep dive — CLI (`kb-ingest`, `kb-ask`, `kb-show`)

### What it does

- **`kb-ingest`** (and `make ingest`) discovers all markdown files in `corpus/`
  (excluding the root `corpus/README.md` inventory), chunks them, resets and populates
  ChromaDB (`./.chroma/`), writes `.chroma/bm25_index.pkl`, and reports file count,
  chunk count, and elapsed time.
- **`kb-ask "<question>"`** loads persisted indices via `HybridRetriever.from_disk()`,
  supports `--mode=bm25|dense|hybrid`, `-k`, `--model`, and `--json`, and prints the
  grounded answer with resolved `[chunk_id]` citations.
- **`kb-show <chunk-id>`** looks up any chunk (accepting bare or `[bracketed]` IDs)
  directly from ChromaDB and prints its metadata and raw text.

### Design decisions

- **Standalone Typer wrappers (`typer.run(...)`).** Each `[project.scripts]` entry
  (`ingest`, `ask`, `show`) delegates via `typer.run(...)` (matching M1's `nl-order`),
  so CLI flags and positional arguments forward cleanly while preserving the grouped
  `app` for `CliRunner` tests and `python -m telecom_ai.rag.cli`.
- **Single source of truth rebuild.** `ingest_corpus()` resets ChromaDB before upserting
  and overwrites `bm25_index.pkl` in the same run so deleted or shortened corpus files
  never leave orphaned chunk IDs behind.

---

## Task 9 deep dive — Q&A eval dataset (`evals/dataset/qa_v1.jsonl`)

- **20 curated Q&A cases** spanning all 6 corpus documents (TMF641, TMF640, NexFibre
  product catalogue, SOP-PROV-001 residential, SOP-PROV-002 business, SOP-PROV-003
  address validation) across factual lookups, "what's required for X" queries,
  error/rollback procedures, and multi-document synthesis.
- **Schema per JSONL line:** `id`, `question`, `expected_chunk_ids` (≥1 deterministic
  `<rel_path>#<index>` ID), `expected_answer_keywords` (deterministic scoring floor),
  and `notes`.
- **CI alignment test (`tests/test_qa_dataset.py`):** Verifies all 20 cases have unique
  IDs, every `expected_chunk_id` exists in the live `chunk_document` output over
  `corpus/`, and every expected keyword appears in the corresponding expected chunk text.

---

## Task 10 deep dive — QA eval runner (`evals/qa_runner.py`)

- **CLI (`python -m evals.qa_runner` / `make eval-qa`):** Evaluates retrieval and cited
  Q&A across `evals/dataset/qa_v1.jsonl` with flags `--model`, `--mode=bm25|dense|hybrid`,
  `-k`, `--no-judge`, and `--retrieval-only`.
- **Metrics reported & saved to `evals/results/qa_<model>_<mode>_<timestamp>.json`:**
  - Retrieval `hit_rate_at_1_pct`, `hit_rate_at_3_pct`, `hit_rate_at_5_pct`
  - `citation_validity_pct` (answers whose citations resolved cleanly)
  - `keyword_overlap_pct` (deterministic floor metric)
  - `judge_correctness_pct` (optional LLM-as-judge `JudgeVerdict { correct, rationale }`)
  - Latency `p50` / `p95` in milliseconds
- **Tests (`tests/test_qa_runner.py`):** Verify `hit_at_k`, `keyword_overlap_score`,
  `--retrieval-only`, `--no-judge`, and full QA + LLM-judge aggregation offline.

---

## M2 Eval Summary (`evals/dataset/qa_v1.jsonl`, 20 cases)

| Metric | `dense` | `bm25` | `hybrid` (`qwen2.5:7b`, `k=5`) | M2 Acceptance Bar |
|---|---:|---:|---:|---:|
| Hit-rate @1 | 30.0% | 50.0% | 50.0% | — |
| Hit-rate @3 | 70.0% | 80.0% | **80.0%** | ≥ 80% ✅ |
| Hit-rate @5 | 80.0% | 95.0% | 90.0% | — |
| Citation validity | — | — | **95.0%** (19/20) | Resolve cleanly ✅ |
| Keyword overlap | — | — | 65.5% | Deterministic floor |
| LLM-judged correctness | — | — | **85.0%** | ≥ 70% ✅ |
| Latency p50 / p95 | — | — | 57.4s / 64.4s | Native Metal GPU |

**Key takeaway:** Pure vector search (`all-MiniLM-L6-v2`) hits only 70% @3 on exact-match-heavy
telecom identifiers (`TMF641`, `SOP-PROV-002`, `ADD-STATICIP-1`, `UPRN`), whereas hybrid RRF
reaches 80% @3 and 90% @5. On the one case where `qwen2.5:7b` hallucinated a non-existent chunk
ID (`sops/new-ftth-residential.md#3`), the `CitationError` validator caught and rejected it
after exhausting retries.
