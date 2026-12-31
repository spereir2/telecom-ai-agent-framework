# Comprehensions

A comprehension builds a collection in one expression. This repository uses list, dict, and generator comprehensions constantly, especially when turning chunks into ids, texts, or embeddings.

## List comprehensions

```38:39:src/telecom_ai/llm/ollama_client.py
        models = data.get("models", [])
        return [str(m["name"]) for m in models if isinstance(m, dict) and "name" in m]
```

Read it as: for each `m` in `models`, if `m` is a dict with a `"name"` key, keep `str(m["name"])`. The result is `list[str]` of model tags from Ollama's `/api/tags` response.

The store builds parallel lists for ChromaDB:

```51:53:src/telecom_ai/rag/store.py
            ids=[chunk.id for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            embeddings=[list(vec) for vec in embeddings],
```

Each comprehension walks `chunks` (or `embeddings`) and extracts one field. That is clearer than three manual `for` loops that append.

Ingest concatenates chunk text for the embedder:

```77:77:src/telecom_ai/rag/cli.py
        embeddings = active_embedder.encode([chunk.text for chunk in chunks])
```

## Filtering inside a comprehension

```43:43:src/telecom_ai/rag/cli.py
    return [p for p in sorted(root.rglob("*.md")) if p.resolve() != readme]
```

`rglob("*.md")` finds markdown files recursively. `sorted` puts them in a stable order. The `if` drops the corpus root `README.md` so licensing notes are not indexed as knowledge.

BM25 keeps only positive scores:

```58:62:src/telecom_ai/rag/bm25_index.py
        scored: list[tuple[int, str, float]] = [
            (idx, chunk_id, float(score))
            for idx, (chunk_id, score) in enumerate(zip(self._chunk_ids, raw_scores, strict=True))
            if float(score) > 0.0
        ]
```

`enumerate(zip(...))` yields `(idx, (chunk_id, score))`. The `if` drops zero-score chunks so they cannot pollute hybrid fusion.

## Dict comprehensions

```17:21:tests/test_qa_dataset.py
    chunks_by_id = {
        chunk.id: chunk
        for path in discover_corpus_files(CORPUS_ROOT)
        for chunk in chunk_document(path, CORPUS_ROOT)
    }
```

This is a **nested** comprehension: for every corpus file, for every chunk of that file, map `chunk.id` to the `Chunk`. The alignment test then checks that every expected eval id exists in this dict.

## Generator expressions

A generator expression looks like a list comprehension with parentheses. It produces values lazily, one at a time.

```91:92:evals/runner.py
    schema_valid_pct = 100 * sum(r.schema_valid for r in results) / len(results)
    total_matches = sum(r.field_matches for r in results)
```

`sum(r.schema_valid for r in results)` counts how many cases were schema-valid. Booleans act as `1` and `0` in arithmetic. There is no intermediate list.

```120:120:src/telecom_ai/rag/qa.py
    valid_ids = frozenset(chunk.id for chunk in chunks)
```

`frozenset` consumes the generator and stores an immutable set of legal citation ids.

```60:60:evals/qa_runner.py
    return any(cid in expected for cid in retrieved_ids[:k])
```

`any(...)` stops at the first True. Hit-rate at k is "did any expected id appear in the top k?".

```31:31:tests/test_chunker.py
    content = "\n".join(f"paragraph {i}" for i in range(5))
```

`str.join` accepts any iterable of strings, including a generator.

## When to use a comprehension

Use a comprehension when you are transforming or filtering a sequence into a new collection. Use a regular `for` loop when the body has several statements, side effects, or early exits — as the chunker's packing loop does in [04-control-flow.md](04-control-flow.md).

## Try this

Rewrite the list comprehension in `OllamaClient.health` as a `for` loop with `append`. Then find one generator expression in `evals/qa_runner.py` and say what it computes.

Hints: [../exercises.md](../exercises.md#01-basics05-comprehensions).

## Further reading

- [Python tutorial: List comprehensions](https://docs.python.org/3/tutorial/datastructures.html#list-comprehensions)
- [Python tutorial: Nested list comprehensions](https://docs.python.org/3/tutorial/datastructures.html#nested-list-comprehensions)
- [Python language reference: Displays for lists, sets and dictionaries](https://docs.python.org/3/reference/expressions.html#displays-for-lists-sets-and-dictionaries)
- [Python language reference: Generator expressions](https://docs.python.org/3/reference/expressions.html#generator-expressions)
- Next: [f-strings](06-f-strings.md)
