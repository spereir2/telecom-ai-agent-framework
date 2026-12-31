# Context managers

A context manager is an object used with `with`. It sets something up, yields control, then cleans up — even if an exception is raised. Files and HTTP clients are the two uses in this repository.

## Files: `with target.open(...)`

```79:80:src/telecom_ai/rag/bm25_index.py
        with target.open("wb") as fh:
            pickle.dump(payload, fh, protocol=pickle.HIGHEST_PROTOCOL)
```

- `target.open("wb")` opens the path for writing bytes.
- `as fh` binds the file object.
- When the `with` block ends, the file is closed, including on error.

Loading uses the matching read mode:

```88:89:src/telecom_ai/rag/bm25_index.py
        with source.open("rb") as fh:
            payload = pickle.load(fh)
```

The BM25 tests write a corrupt pickle the same way:

```166:167:tests/test_bm25_index.py
    with corrupt.open("wb") as fh:
        pickle.dump({"unexpected": True}, fh)
```

`Path.read_text` / `write_text` close the file internally, so many call sites never mention `with`. The chunker reads a whole document in one call:

```41:41:src/telecom_ai/rag/chunker.py
    lines = _lines_with_headings(path.read_text(encoding="utf-8"))
```

## Async HTTP clients: `async with`

```28:29:src/telecom_ai/llm/ollama_client.py
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0)) as client:
                resp = await client.get(f"{self.host}/api/tags")
```

`httpx.AsyncClient` is an **async** context manager. Entering it allocates connection resources; exiting it closes them. `async with` requires an `async def` function. See [03-advanced/01-async-await.md](../03-advanced/01-async-await.md).

`generate_json` uses a longer timeout budget:

```58:61:src/telecom_ai/llm/ollama_client.py
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(connect=10.0, read=self.timeout, write=30.0, pool=5.0)
            ) as client:
                resp = await client.post(f"{self.host}/api/chat", json=payload)
```

Each call creates a fresh client, uses it once, and closes it. That is simple and safe for a CLI that makes one or two requests. A long-running server might keep a client open; this project does not.

## `pytest.raises` is a context manager too

```44:46:tests/test_schemas.py
def test_bandwidth_must_be_positive() -> None:
    with pytest.raises(ValidationError):
        RequestedBandwidth(downstream=0)
```

The block is expected to raise. If it does not, the test fails. `pytest.raises` is covered again in [13-pytest.md](13-pytest.md).

## Why not write your own?

This codebase does not define `__enter__` / `__exit__` or `__aenter__` / `__aexit__`. It uses context managers from the standard library, httpx, and pytest. Knowing how to **use** `with` is enough to read every file here.

## Try this

Find every `with` and `async with` in `src/telecom_ai/`. For each, name the resource being managed and what cleanup you expect.

Hints: [../exercises.md](../exercises.md#02-intermediate07-context-managers).

## Further reading

- [Python tutorial: Reading and writing files](https://docs.python.org/3/tutorial/inputoutput.html#reading-and-writing-files)
- [Python reference: The `with` statement](https://docs.python.org/3/reference/compound_stmts.html#the-with-statement)
- [Library reference: `contextlib`](https://docs.python.org/3/library/contextlib.html)
- [httpx: Async support](https://www.python-httpx.org/async/)
- Next: [Decorators](08-decorators.md)
