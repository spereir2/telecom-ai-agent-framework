# Control flow

Control flow decides which lines run, and how many times. This codebase uses `if`, `for`, early `return`, and `try` / `except`. It does not use `match` / `case` or `while` loops in application code.

## `if`, `elif`, and `else`

```35:38:src/telecom_ai/rag/chunker.py
    if max_tokens <= 0:
        raise ValueError("max_tokens must be positive")
    if not 0 <= overlap_tokens < max_tokens:
        raise ValueError("overlap_tokens must be non-negative and less than max_tokens")
```

Each `if` is a guard. Invalid budgets fail immediately with `ValueError` rather than producing nonsense chunks. `not 0 <= overlap_tokens < max_tokens` is a chained comparison: overlap must sit in `[0, max_tokens)`.

Retriever mode is a three-way branch:

```101:107:src/telecom_ai/rag/retriever.py
        if resolved_mode is RetrieverMode.bm25:
            scored_ids = self._bm25.query(query, k=k)
        elif resolved_mode is RetrieverMode.dense:
            query_vec = self._embedder.encode_one(query)
            dense_hits = self._store.query_dense(query_vec, k=k)
            scored_ids = [(cid, 1.0 - dist) for cid, dist in dense_hits]
        else:
```

`elif` means "else if". The final `else` is hybrid mode. `is` compares identity with the enum member; see [02-intermediate/04-enums.md](../02-intermediate/04-enums.md).

A one-line conditional expression picks a value:

```50:50:src/telecom_ai/llm/ollama_client.py
            "format": schema if schema is not None else "json",
```

If a JSON schema was supplied, Ollama is asked to follow it; otherwise the client requests generic JSON.

## Truthiness and empty checks

```97:98:src/telecom_ai/rag/retriever.py
        if not query.strip():
            return []
```

`query.strip()` removes whitespace. An empty string is falsy, so `not query.strip()` catches blank questions. The function returns an empty list instead of calling the index.

```40:41:src/telecom_ai/rag/embeddings.py
        if not texts:
            return []
```

An empty sequence is also falsy. `encode([])` returns `[]` without loading the embedding model.

## `for` loops

```47:53:src/telecom_ai/rag/chunker.py
    for line, headings in lines:
        tokens = _token_count(line)
        if buffer and buffer_tokens + tokens > max_tokens:
            _append_chunk(chunks, buffer, source)
            buffer, buffer_tokens = _overlap_tail(buffer, overlap_tokens)
        buffer.append((line, headings))
        buffer_tokens += tokens
```

`for line, headings in lines` unpacks each `_Line` tuple. The loop packs lines into a buffer until the token budget would overflow, then flushes a chunk and seeds the next buffer with overlap.

Retry logic uses `range`:

```31:32:src/telecom_ai/llm/structured.py
    for _ in range(retries + 1):
        try:
```

`range(retries + 1)` yields `0, 1, ..., retries`. The loop variable is `_` because the attempt number is unused. With the default `max_retries=2`, the model gets three attempts.

`enumerate` adds a counter:

```39:39:src/telecom_ai/rag/qa.py
    for idx, chunk in enumerate(chunks, start=1):
```

`start=1` makes the prompt labels `[1]`, `[2]`, ... rather than zero-based.

## Early `return` and `continue`

```99:100:src/telecom_ai/rag/chunker.py
    if not text.strip():
        return
```

`_append_chunk` returns without appending when the buffer is only whitespace. That is how an empty document yields no chunks.

```70:74:src/telecom_ai/rag/qa.py
        if not cid:
            continue
        if cid not in allowed:
            invalid.append(cid)
            continue
```

`continue` skips the rest of the current iteration. Empty citations are ignored; unknown ids are recorded and skipped so they are not added to `cleaned`.

## `try` / `except`

```31:41:src/telecom_ai/llm/structured.py
    for _ in range(retries + 1):
        try:
            raw = await client.generate_json(system=system, user=current_user, schema=schema)
            data = json.loads(raw)
            return model_cls.model_validate(data)
        except (json.JSONDecodeError, ValidationError, OllamaError) as exc:
            last_error = exc
            current_user = (
                f"{user}\n\nYour previous response was invalid: {exc}\n"
                f"Return ONLY a JSON object matching the provided schema."
            )
```

The `try` block is the happy path: call the model, parse JSON, validate. If any of the three listed errors occurs, the `except` block stores it and rewrites the user prompt. A successful `return` leaves the loop. Exceptions are covered in more depth in [07-exceptions.md](07-exceptions.md).

## Identity versus equality

```101:101:src/telecom_ai/rag/retriever.py
        if resolved_mode is RetrieverMode.bm25:
```

`is` asks "is this the same object?". Enum members are singletons, so `is` is the usual check. Tests use `==` for values:

```33:33:tests/test_schemas.py
    assert order.state is OrderState.DRAFT
```

and `==` for strings and numbers. Prefer `==` unless you specifically mean identity (`None` is the other common `is` case: `if timeout is None`).

## Try this

Read `HybridRetriever.retrieve` in `src/telecom_ai/rag/retriever.py`. Trace what happens for `query="   "`, for `mode="bm25"`, and for `mode="hybrid"`. Which lines run in each case?

Hints: [../exercises.md](../exercises.md#01-basics04-control-flow).

## Further reading

- [Python tutorial: `if` statements](https://docs.python.org/3/tutorial/controlflow.html#if-statements)
- [Python tutorial: `for` statements](https://docs.python.org/3/tutorial/controlflow.html#for-statements)
- [Python tutorial: Handling exceptions](https://docs.python.org/3/tutorial/errors.html#handling-exceptions)
- [Library reference: Truth value testing](https://docs.python.org/3/library/stdtypes.html#truth-value-testing)
- Next: [Comprehensions](05-comprehensions.md)
