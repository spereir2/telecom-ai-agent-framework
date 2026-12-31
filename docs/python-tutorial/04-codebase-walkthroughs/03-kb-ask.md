# Walkthrough: `kb-ask` from question to cited answer

This tour follows the README sample:

```bash
kb-ask "What fields must a TMF641 ServiceOrder include?"
```

Prerequisites: `make ingest` has built `.chroma/`, and Ollama is running.

## 1. Console script → `ask` → `_ask_cmd`

```207:208:src/telecom_ai/rag/cli.py
def ask() -> None:
    typer.run(_ask_cmd)
```

`_ask_cmd` accepts the question plus `-k`, `--mode`, `--chroma`, `--model`, `--embedding-model`, and `--json`.

## 2. Load indexes from disk

```139:142:src/telecom_ai/rag/cli.py
        retriever = HybridRetriever.from_disk(
            chroma_path=chroma_path,
            model_name=embedding_model,
        )
```

`from_disk` in `src/telecom_ai/rag/retriever.py` opens `Store`, loads `BM25Index`, and constructs an `Embedder`. If the pickle is missing, the CLI prints a hint to run `make ingest` and exits 1.

## 3. Bridge into async QA

```149:161:src/telecom_ai/rag/cli.py
    client = OllamaClient(model=model) if model else None

    async def _run() -> Answer:
        return await answer_with_citations(
            question,
            retriever,
            k=k,
            mode=mode,
            client=client,
        )

    try:
        answer = asyncio.run(_run())
```

Default `k` is 5 and default mode is `hybrid`.

## 4. Retrieve

`answer_with_citations` in `src/telecom_ai/rag/qa.py` first rejects a blank question, then calls `retriever.retrieve(question, k=k, mode=mode)`.

For hybrid mode, `HybridRetriever.retrieve`:

1. Asks BM25 for `max(k*3, 20)` ids.
2. Embeds the question and asks Chroma for the same number of dense neighbours.
3. Fuses rankings with `reciprocal_rank_fusion`.
4. Hydrates the top `k` ids via `Store.get_many`.
5. Returns `RetrievedChunk` objects with scores.

`--mode bm25` skips the embedder. `--mode dense` skips BM25. See [../03-advanced/06-bm25-and-hybrid-retrieval.md](../03-advanced/06-bm25-and-hybrid-retrieval.md).

## 5. Generate and verify citations

`generate_cited_answer`:

1. If retrieval returned nothing, return the no-context `Answer` without calling Ollama.
2. Build the numbered context prompt (`build_qa_user_prompt`).
3. Create a bound `Answer` subclass for these chunk ids (`_bound_answer_model`).
4. `await coerce_to_model(...)` with the QA system prompt.
5. On citation failure after retries, raise `CitationError`.

The structured-output loop is the same one `nl-order` uses. See [../03-advanced/07-cited-qa.md](../03-advanced/07-cited-qa.md) and [../03-advanced/09-dynamic-models.md](../03-advanced/09-dynamic-models.md).

## 6. Print text or JSON

```166:177:src/telecom_ai/rag/cli.py
    if as_json:
        _console.print(answer.model_dump_json(indent=2), markup=False)
        return

    _console.print(answer.text, markup=False)
    _console.print()
    if answer.citations:
        _console.print("[bold]Citations:[/bold]")
        for cid in answer.citations:
            _console.print(f"  - [{cid}]", markup=False)
    else:
        _console.print("[bold]Citations:[/bold] (none)")
```

`markup=False` keeps `[chunk-id]` from being parsed as Rich style tags.

## 7. Audit a citation with `kb-show`

```186:191:src/telecom_ai/rag/cli.py
    clean_id = chunk_id.strip().strip("[]").strip()
    store = Store(persist_path=Path(chroma))
    chunk = store.get(clean_id)
    if chunk is None:
        _err_console.print(f"[red]Error:[/red] Chunk not found: {clean_id}")
        raise typer.Exit(code=1)
```

`kb-show` accepts bare or bracketed ids, loads the chunk from Chroma, and prints metadata plus raw text. That is the human check that a citation points at real corpus content.

## Files touched, in order

| Step | File | Symbol |
|---|---|---|
| Entry | `src/telecom_ai/rag/cli.py` | `ask`, `_ask_cmd` |
| Load | `src/telecom_ai/rag/retriever.py` | `HybridRetriever.from_disk` |
| Retrieve | `src/telecom_ai/rag/retriever.py` | `retrieve`, `reciprocal_rank_fusion` |
| Lexical | `src/telecom_ai/rag/bm25_index.py` | `BM25Index.query` |
| Dense | `src/telecom_ai/rag/embeddings.py`, `store.py` | `encode_one`, `query_dense` |
| QA | `src/telecom_ai/rag/qa.py` | `answer_with_citations`, `generate_cited_answer` |
| LLM | `src/telecom_ai/llm/structured.py`, `ollama_client.py` | `coerce_to_model`, `generate_json` |
| Inspect | `src/telecom_ai/rag/cli.py` | `_show_cmd` |

## Try this

Run `kb-ask` with `--mode bm25 --json` on a question about `SOP-PROV-002`. Parse the JSON and pass one citation to `kb-show`.

Hints: [../exercises.md](../exercises.md#04-walkthroughs03-kb-ask).

## Further reading

- Architecture tasks 6–8: [../../architecture-m2.md](../../architecture-m2.md)
- Next: [Eval harnesses](04-eval-harnesses.md)
