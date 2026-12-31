# Embeddings and the vector store

Dense retrieval represents each chunk as a vector of floats. Similar texts land near each other. This project uses **sentence-transformers** (`all-MiniLM-L6-v2`) for embeddings and **ChromaDB** as the persistent vector store.

## Lazy model loading

```29:34:src/telecom_ai/rag/embeddings.py
    def _get_model(self) -> Any:
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
        return self._model
```

The `import` sits **inside** the method. Importing `telecom_ai.rag` or running `kb-show` does not load PyTorch. The first non-empty `encode` call constructs `SentenceTransformer` and caches it on `self._model`.

`encode([])` returns immediately without calling `_get_model`:

```40:41:src/telecom_ai/rag/embeddings.py
        if not texts:
            return []
```

Tests assert that empty input leaves the fake constructor uncalled.

## Batched encode

```43:52:src/telecom_ai/rag/embeddings.py
        model = self._get_model()
        raw = model.encode(
            list(texts),
            batch_size=batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=self.normalize,
        )
        rows = raw.tolist() if hasattr(raw, "tolist") else raw
        return [[float(v) for v in row] for row in rows]
```

- Default `batch_size=64` matches ingest of the small corpus.
- `normalize_embeddings=True` (the `Embedder` default) makes cosine similarity well-behaved.
- The result is converted to plain `list[list[float]]` so the rest of the code does not depend on NumPy types.
- `encode_one` is `self.encode([text])[0]`.

The default model name is a module constant:

```8:8:src/telecom_ai/rag/embeddings.py
DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
```

## Chroma `Store`

```29:39:src/telecom_ai/rag/store.py
        self._client: Any = chromadb.PersistentClient(
            path=str(self.persist_path),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection: Any = self._get_or_create_collection()

    def _get_or_create_collection(self) -> Any:
        return self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
```

- `PersistentClient` writes under `.chroma/` by default.
- Telemetry is disabled.
- `hnsw:space: cosine` matches normalised MiniLM vectors.

`add` upserts ids, documents, embeddings, and metadata:

```50:62:src/telecom_ai/rag/store.py
        self._collection.upsert(
            ids=[chunk.id for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            embeddings=[list(vec) for vec in embeddings],
            metadatas=[
                {
                    "source": chunk.source,
                    "headings": json.dumps(chunk.headings),
                    "index": chunk.index,
                }
                for chunk in chunks
            ],
        )
```

Upsert means re-adding the same id replaces the old row. `ingest_corpus` still calls `store.reset()` first so deleted files cannot leave stale ids behind.

## Dense query

```72:79:src/telecom_ai/rag/store.py
        result = self._collection.query(
            query_embeddings=[list(embedding)],
            n_results=min(k, total),
            include=["distances"],
        )
        ids: list[str] = (result.get("ids") or [[]])[0]
        distances: list[float] = (result.get("distances") or [[]])[0]
        return [(str(cid), float(dist)) for cid, dist in zip(ids, distances, strict=True)]
```

Chroma returns **distances** (lower is closer). The retriever converts them to similarity with `1.0 - dist` so every mode is higher-is-better. `n_results` is clamped to the collection size; an empty store returns `[]`.

`get_many` hydrates full `Chunk` objects after ranking, so BM25 and dense search can return ids first and fetch text once.

## Tests without downloading MiniLM

`tests/test_embeddings_store.py` monkeypatches `SentenceTransformer` with a fake that returns vectors derived from string length. Store tests use a real `PersistentClient` on `tmp_path` with hand-written 2-D or 3-D vectors. That split keeps CI offline and still exercises Chroma persistence.

## Try this

Read `test_store_persists_across_reopen`. Which two `Store` instances share one path, and what does the second instance prove?

Hints: [../exercises.md](../exercises.md#03-advanced05-embeddings-and-vector-store).

## Further reading

- [sentence-transformers documentation](https://www.sbert.net/)
- [Chroma documentation](https://docs.trychroma.com/)
- [all-MiniLM-L6-v2 model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
- Next: [BM25 and hybrid retrieval](06-bm25-and-hybrid-retrieval.md)
