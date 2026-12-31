# Exercises

Each chapter ends with a short task. Hints come first; answers follow. Try the task before reading the answer.

## 01-basics/01-modules-packages-and-imports

**Hint.** Open `src/telecom_ai/rag/cli.py` and read the import block near the top. `ingest_corpus` uses chunking, embeddings, store, and BM25. `kb-ask` uses the retriever, QA, and Ollama.

**Answer.** Imports from this package:

- `telecom_ai.llm.ollama_client`: `OllamaClient`, `OllamaError` — ask path / error handling
- `telecom_ai.llm.structured`: `StructuredOutputError` — ask path
- `telecom_ai.rag.bm25_index`: `BM25Index` — ingest
- `telecom_ai.rag.chunker`: `Chunk`, `chunk_document` — ingest
- `telecom_ai.rag.embeddings`: `Embedder` — ingest (and optionally ask via `from_disk`)
- `telecom_ai.rag.qa`: `Answer`, `answer_with_citations` — ask
- `telecom_ai.rag.retriever`: `HybridRetriever`, `RetrieverMode` — ask
- `telecom_ai.rag.store`: `Store` — ingest and show

## 01-basics/02-functions

**Hint.** Look at `build_qa_user_prompt`, `validate_citations`, and `generate_cited_answer`.

**Answer.**

- `build_qa_user_prompt(question: str, chunks: Sequence[RetrievedChunk]) -> str` — no keyword-only args.
- `validate_citations(answer: Answer, valid_ids: Collection[str]) -> Answer` — no keyword-only args.
- `generate_cited_answer(question, chunks, *, client=None, max_retries=None) -> Answer` — `client` and `max_retries` are keyword-only.

## 01-basics/03-data-types-and-collections

**Hint.** Search `store.py` for `[`, `{`, and `zip`.

**Answer.** Examples: `ids: list[str] = ...` holds chunk ids from Chroma; `chunks: dict[str, Chunk] = {}` maps id to chunk; `zip(ids, distances, strict=True)` pairs dense hits.

## 01-basics/04-control-flow

**Hint.** Read `retrieve` from the `k <= 0` check through the mode branch.

**Answer.** Blank query returns `[]` before any index call. `bm25` calls only `_bm25.query`. `hybrid` queries both rankers with a wider `candidate_k`, fuses, then truncates to `k`.

## 01-basics/05-comprehensions

**Hint.** A `for` loop with `append` can replace the health-check comprehension. In `qa_runner.py`, look for `sum(...)`.

**Answer.** Equivalent loop:

```python
names = []
for m in models:
    if isinstance(m, dict) and "name" in m:
        names.append(str(m["name"]))
```

`sum(r.hit_at_1 for r in results)` counts hit-at-1 cases.

## 01-basics/06-f-strings

**Hint.** Search `cli.py` for `f"`.

**Answer.** Examples: missing-index hint interpolates `exc`; ingest summary interpolates `stats.files`, `stats.chunks`, `stats.chroma_path`, and `{stats.elapsed_seconds:.2f}`; citation lines interpolate `cid`.

## 01-basics/07-exceptions

**Hint.** Grep for `class` and `Error`.

**Answer.**

- `OllamaError(RuntimeError)` — raised in `OllamaClient.health` / `generate_json`
- `StructuredOutputError(RuntimeError)` — raised at the end of `coerce_to_model`
- `CitationError(StructuredOutputError)` — raised in `validate_citations` and re-raised from `generate_cited_answer`

## 01-basics/08-type-hints-basics

**Hint.** Read the `chunk_document` signature and the annotated locals `chunks` and `buffer`.

**Answer.** `path: Path`, `corpus_root: Path`, `max_tokens: int = 512`, `overlap_tokens: int = 64`, return `list[Chunk]`. Locals include `chunks: list[Chunk] = []` and `buffer: list[_Line] = []`.

## 02-intermediate/01-classes

**Hint.** Read `class Store` and group methods by whether they call `upsert`, `delete_collection`, or only `query`/`get`/`count`.

**Answer.** Writers: `add`, `reset`. Readers: `query_dense`, `get`, `get_many`, `count`. `__init__` opens the client and collection.

## 02-intermediate/02-dataclasses

**Hint.** `Chunk` is mutable; `IngestStats` is frozen.

**Answer.** Assigning `chunk.text = "..."` works. Assigning `stats.chunks = 0` raises `dataclasses.FrozenInstanceError`.

## 02-intermediate/03-pydantic-models

**Hint.** In the JSON schema, find `$defs` or `properties` for `service_type`.

**Answer.** The enum values are `ftth_residential`, `ftth_business`, `fttc`, and `leased_line`.

## 02-intermediate/04-enums

**Hint.** `RetrieverMode("vector")` is not a member.

**Answer.** `list(ServiceType)` prints the four members. `ServiceType.FTTC.value` is `"fttc"`. `RetrieverMode("hybrid")` returns `RetrieverMode.hybrid`. `RetrieverMode("vector")` raises `ValueError`.

## 02-intermediate/05-pydantic-settings

**Hint.** Environment names use the `TELECOM_AI_` prefix and uppercase field names.

**Answer.** `TELECOM_AI_MAX_RETRIES=0` changes `max_retries` from `2` to `0`. Other fields stay at defaults unless also overridden.

## 02-intermediate/06-typing

**Hint.** Callers pass lists, but the functions only iterate or test membership.

**Answer.** `Sequence[RetrievedChunk]` lets tests pass a list slice. `Collection[str]` accepts a set of ids. `frozenset[str]` is immutable and hashable, suitable for closing over in the nested validator.

## 02-intermediate/07-context-managers

**Hint.** Grep `src/telecom_ai` for `with `.

**Answer.** `async with httpx.AsyncClient` in `ollama_client.py` closes HTTP connections. `with target.open("wb")` / `with source.open("rb")` in `bm25_index.py` close pickle files.

## 02-intermediate/08-decorators

**Hint.** Grep `src/telecom_ai` for lines starting with `@`.

**Answer.** dataclasses: `@dataclass`. Pydantic: `@field_validator`, `@classmethod` (also a builtin), `@model_validator`. Typer: `@app.command(...)`. Builtin: `@classmethod` on `BM25Index` and `HybridRetriever`.

## 02-intermediate/09-iterators

**Hint.** Walk `_overlap_tail` from the end of the buffer.

**Answer.** Token counts 2+2+2 with budget 3: the last line (2) fits; adding the previous line (2+2=4) exceeds 3, so the tail is only the last line.

## 02-intermediate/10-pathlib-json-regex-pickle

**Hint.** Compare with `test_tokenize_lowercases_and_splits_punctuation`.

**Answer.** `['tmf641', 'sop', 'prov', '002', '500mbps', 'xgs', 'pon']`.

## 02-intermediate/11-httpx

**Hint.** Read the asserts at the end of that test.

**Answer.** URL `http://test:11434/api/chat` and `options == {"num_ctx": 8192}`.

## 02-intermediate/12-typer-and-rich

**Hint.** Match `--help` output to `typer.Argument` / `typer.Option` defaults in `cli.py` files.

**Answer.** `nl-order` takes a positional `text` and optional `--model`/`-m`. `kb-ask` takes a positional question plus `-k`, `--mode`, `--chroma`, `--model`, `--embedding-model`, and `--json`.

## 02-intermediate/13-pytest

**Hint.** `Section B` is a sibling of `Section A`, so the stack must pop `Sub A1`.

**Answer.** After `## Section B`, the heading stack is `["Title", "Section B"]`. Leaving `Sub A1` would mean the pop-while-same-or-deeper rule failed.

## 03-advanced/01-async-await

**Hint.** Grep for `asyncio.run`.

**Answer.**

- `src/telecom_ai/cli.py` — `_run` around `coerce_to_model` (`nl-order`)
- `src/telecom_ai/rag/cli.py` — `_run` around `answer_with_citations` (`kb-ask`)
- `evals/runner.py` — `run`
- `evals/qa_runner.py` — `run_qa_eval`

## 03-advanced/02-structured-outputs

**Hint.** `max_retries=1` means two attempts.

**Answer.** The mock supplies `["not json", "still not json"]`. The test expects `StructuredOutputError`.

## 03-advanced/03-prompts-and-few-shot

**Hint.** Compare the two `output` dicts.

**Answer.** The business example adds `line2`, `contract_term_months`, and `static_ip`, and uses `Gbps` with `ftth_business`. The residential example includes `upstream` and omits contract/static IP.

## 03-advanced/04-rag-chunking

**Hint.** Run the snippet in the chapter; counts depend on the default 512/64 budget.

**Answer.** Print `len(chunks)` from the snippet. Architecture notes say corpus files typically yield about 3–5 chunks each at the default budget. The first id is `tmf/tmf641-service-ordering.md#0`.

## 03-advanced/05-embeddings-and-vector-store

**Hint.** `first` writes; `reopened` is a new `Store` on the same path.

**Answer.** Persistence: the second client sees `count() == 2`, can `get` the TMF chunk, and dense-queries the nearest neighbour. That proves Chroma wrote to disk rather than keeping an in-memory-only collection.

## 03-advanced/06-bm25-and-hybrid-retrieval

**Hint.** Rank 1 contributes `1/(60+1)`; rank 3 contributes `1/(60+3)`.

**Answer.** `1/61 + 1/63`.

## 03-advanced/07-cited-qa

**Hint.** Read the first mock payload and the asserts on `recorded[1]`.

**Answer.** The first response cites `fake/doc.md#9`. The retry user message must contain `Unresolved citation(s):` and `fake/doc.md#9`.

## 03-advanced/08-evaluation-harnesses

**Hint.** JSONL is one object per line; `json.loads` each line.

**Answer.** Example: `tmf641-serviceorder-required` expects `tmf/tmf641-service-ordering.md#1` and keywords such as `serviceOrderItem`. Chunk that file with `chunk_document` and print the matching chunk's `headings`.

## 03-advanced/09-dynamic-models

**Hint.** Think about accidental mutation and about what `coerce_to_model` catches.

**Answer.** A `frozenset` cannot be mutated by the validator and is a stable snapshot of legal ids. `CitationError` is not a `ValueError`, and Pydantic would not turn it into `ValidationError`, so the retry loop would not see it.

## 03-advanced/10-packaging-and-ci

**Hint.** `make ci` runs Ruff, mypy, and pytest.

**Answer.** If Ruff fails, see `[tool.ruff]`. If mypy fails, see `[tool.mypy]`. If pytest fails, see `[tool.pytest.ini_options]` and the failing test file.

## 04-walkthroughs/01-nl-order

**Hint.** Retry tests live in `tests/test_ollama_client.py`.

**Answer.** `test_coerce_to_model_retries_on_invalid_json` and `test_coerce_to_model_exhausts_retries` cover the loop `nl-order` uses. Schema tests cover the validation half.

## 04-walkthroughs/02-kb-ingest

**Hint.** `kb-show` needs a real id from ingest.

**Answer.** After ingest, `kb-show tmf/tmf641-service-ordering.md#0` should print `source: tmf/tmf641-service-ordering.md` and the opening headings of that excerpt.

## 04-walkthroughs/03-kb-ask

**Hint.** `--json` prints an `Answer` object; citations are unbracketed in the JSON list.

**Answer.** `kb-ask --mode bm25 --json "What does SOP-PROV-002 require for business FTTH?"` returns JSON with `text` and `citations`. Pass one citation id to `kb-show`.

## 04-walkthroughs/04-eval-harnesses

**Hint.** M1 cases have `input` / `expected`. M2 cases have `question` / `expected_chunk_ids` / `expected_answer_keywords`.

**Answer.** M1: `input` goes to `build_user_prompt`; `expected` goes to `_score_fields`. M2: `question` goes to `retrieve` and QA; `expected_chunk_ids` go to `hit_at_k`; `expected_answer_keywords` go to `keyword_overlap_score` and the judge prompt.

Back to the [tutorial home](README.md).
