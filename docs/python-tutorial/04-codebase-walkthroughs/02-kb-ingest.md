# Walkthrough: `kb-ingest` from corpus to indexes

This tour follows:

```bash
make ingest
# equivalent: kb-ingest
```

No Ollama call is required. The embedding model may download on first use.

## 1. Console script → `ingest` → `_ingest_cmd`

`pyproject.toml` maps `kb-ingest` to `telecom_ai.rag.cli:ingest`.

```203:204:src/telecom_ai/rag/cli.py
def ingest() -> None:
    typer.run(_ingest_cmd)
```

`_ingest_cmd` reads Typer options (`--corpus`, `--chroma`, `--embedding-model`, `--max-tokens`, `--overlap-tokens`) and calls `ingest_corpus`.

## 2. Discover markdown files

```37:43:src/telecom_ai/rag/cli.py
def discover_corpus_files(corpus_root: Path) -> list[Path]:
    """Return sorted markdown files under ``corpus_root``, excluding root README.md."""
    root = Path(corpus_root).resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Corpus directory not found: {corpus_root}")
    readme = root / "README.md"
    return [p for p in sorted(root.rglob("*.md")) if p.resolve() != readme]
```

On the real corpus this yields six files: two TMF excerpts, the product catalogue, and three SOPs. The inventory `corpus/README.md` is skipped.

## 3. Chunk every file

```58:67:src/telecom_ai/rag/cli.py
    chunks: list[Chunk] = []
    for path in files:
        chunks.extend(
            chunk_document(
                path,
                corpus_root,
                max_tokens=max_tokens,
                overlap_tokens=overlap_tokens,
            )
        )
```

`chunk_document` in `src/telecom_ai/rag/chunker.py` returns `Chunk` objects with deterministic ids. See [../03-advanced/04-rag-chunking.md](../03-advanced/04-rag-chunking.md).

## 4. Reset Chroma and embed

```72:78:src/telecom_ai/rag/cli.py
    store = Store(persist_path=resolved_chroma)
    store.reset()

    if chunks:
        active_embedder = embedder or Embedder()
        embeddings = active_embedder.encode([chunk.text for chunk in chunks])
        store.add(chunks, embeddings)
```

- `Store.reset` drops and recreates the `telecom_kb` collection so a shortened corpus cannot leave orphans.
- `Embedder.encode` lazily loads MiniLM and returns one vector per chunk.
- `Store.add` upserts ids, texts, vectors, and JSON-encoded headings.

If `chunks` is empty, embedding is skipped. BM25 is still rebuilt.

## 5. Build and save BM25

```80:80:src/telecom_ai/rag/cli.py
    BM25Index.build(chunks).save(bm25_path)
```

`bm25_path` is `<chroma>/bm25_index.pkl`. Headings are indexed with body text. See [../03-advanced/06-bm25-and-hybrid-retrieval.md](../03-advanced/06-bm25-and-hybrid-retrieval.md).

## 6. Return stats and print

`ingest_corpus` returns a frozen `IngestStats` dataclass: file count, chunk count, elapsed seconds, and paths. `_ingest_cmd` prints a one-line summary. Failures (`FileNotFoundError`, `ValueError`) become a red error and exit code 1.

## 7. What landed on disk

| Path | Contents |
|---|---|
| `.chroma/` | Chroma persistent store |
| `.chroma/bm25_index.pkl` | Pickled BM25 payload |

Both are gitignored. `make doctor` reports whether the pickle exists.

## Files touched, in order

| Step | File | Symbol |
|---|---|---|
| Entry | `src/telecom_ai/rag/cli.py` | `ingest`, `_ingest_cmd`, `ingest_corpus` |
| Discover | `src/telecom_ai/rag/cli.py` | `discover_corpus_files` |
| Chunk | `src/telecom_ai/rag/chunker.py` | `chunk_document` |
| Embed | `src/telecom_ai/rag/embeddings.py` | `Embedder.encode` |
| Vectors | `src/telecom_ai/rag/store.py` | `Store.reset`, `Store.add` |
| Lexical | `src/telecom_ai/rag/bm25_index.py` | `BM25Index.build`, `save` |

## Related tests

`tests/test_rag_cli.py::test_kb_ingest_and_rebuild_removes_stale_chunks` ingests a mini corpus, deletes one file, re-ingests, and asserts `kb-show` can no longer find the stale id.

## Try this

After a successful ingest, run `kb-show` on the first TMF641 chunk id you printed in the chunking chapter. Confirm `source` and `headings`.

Hints: [../exercises.md](../exercises.md#04-walkthroughs02-kb-ingest).

## Further reading

- Architecture pipeline: [../../architecture-m2.md](../../architecture-m2.md)
- Corpus inventory: [../../../corpus/README.md](../../../corpus/README.md)
- Next: [kb-ask](03-kb-ask.md)
