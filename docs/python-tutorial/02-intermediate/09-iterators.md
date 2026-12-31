# Iterators

An iterator produces items one at a time. `for` loops consume iterators. This chapter covers the iterator tools the codebase actually uses: `zip`, `enumerate`, `reversed`, `iter` / `next`, and `itertools.pairwise`. There are no generator functions (`yield`) in this repository.

## `zip` walks two lists together

```79:79:src/telecom_ai/rag/store.py
        return [(str(cid), float(dist)) for cid, dist in zip(ids, distances, strict=True)]
```

Chroma returns parallel lists of ids and distances. `zip` pairs them. `strict=True` (Python 3.10+) raises if the lists have different lengths, which would otherwise silently drop items.

The store rebuilds chunks from three lists:

```99:100:src/telecom_ai/rag/store.py
        for cid, doc, meta in zip(ids, documents, metadatas, strict=True):
            chunks[str(cid)] = _chunk_from_record(str(cid), str(doc), meta)
```

BM25 zips stored ids with the score array from `rank_bm25`:

```60:60:src/telecom_ai/rag/bm25_index.py
            for idx, (chunk_id, score) in enumerate(zip(self._chunk_ids, raw_scores, strict=True))
```

## `enumerate` adds an index

Already seen in [01-basics/04-control-flow.md](../01-basics/04-control-flow.md): QA prompts number chunks from 1 with `enumerate(chunks, start=1)`. BM25 uses the default start of 0 so ties can fall back to corpus order.

## `reversed` for overlap tails

```88:93:src/telecom_ai/rag/chunker.py
    for line, headings in reversed(buffer):
        tokens = _token_count(line)
        if count + tokens > overlap_tokens:
            break
        tail.insert(0, (line, headings))
        count += tokens
```

The overlap is the **end** of the previous buffer. Walking `reversed(buffer)` starts at the last line. `tail.insert(0, ...)` rebuilds forward order. The loop `break`s when adding another line would exceed `overlap_tokens`.

## `iter` and `next` in mock HTTP

```30:34:tests/test_ollama_client.py
    iterator = iter(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        content = next(iterator)
        return httpx.Response(200, json={"message": {"content": content}})
```

`iter(responses)` creates an iterator over the canned strings. Each HTTP call runs `next(iterator)` and consumes one response. The retry test supplies `["not json", json.dumps(...)]`, so the first call fails to parse and the second succeeds.

If the model is called more times than there are responses, `next` raises `StopIteration` and the test fails — a useful tripwire.

## `dict.fromkeys` preserves order while uniquing

```89:89:src/telecom_ai/rag/store.py
        unique_ids = list(dict.fromkeys(chunk_ids))
```

`get_many` may receive duplicate ids. `dict.fromkeys` keeps the first occurrence of each key and preserves insertion order (Python 3.7+). `list(...)` turns the keys back into a list for Chroma.

## `pairwise` in tests

```1:1:tests/test_chunker.py
from itertools import pairwise
```

```89:90:tests/test_chunker.py
    for prev, nxt in pairwise(chunks):
        assert prev.text.splitlines()[-1] == nxt.text.splitlines()[0]
```

`pairwise(chunks)` yields `(chunk0, chunk1)`, `(chunk1, chunk2)`, and so on. The test checks that consecutive chunks overlap on a shared line. `pairwise` is Python 3.10+; this project requires 3.12.

## Generator expressions are iterators

[01-basics/05-comprehensions.md](../01-basics/05-comprehensions.md) showed `(r.schema_valid for r in results)`. That object is an iterator: `sum` pulls values until it is exhausted.

## Try this

Read `_overlap_tail` in `src/telecom_ai/rag/chunker.py`. For a buffer of three lines with token counts 2, 2, and 2, and `overlap_tokens=3`, which lines end up in the tail?

Hints: [../exercises.md](../exercises.md#02-intermediate09-iterators).

## Further reading

- [Python tutorial: Iterators](https://docs.python.org/3/tutorial/classes.html#iterators)
- [Library reference: `zip`](https://docs.python.org/3/library/functions.html#zip)
- [Library reference: `enumerate`](https://docs.python.org/3/library/functions.html#enumerate)
- [Library reference: `itertools.pairwise`](https://docs.python.org/3/library/itertools.html#itertools.pairwise)
- Next: [pathlib, JSON, regex, and pickle](10-pathlib-json-regex-pickle.md)
