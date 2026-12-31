# Data types and collections

Python values have types. This chapter covers the built-in types you will see on almost every page of this repository.

## Strings, numbers, booleans, and `None`

```7:11:src/telecom_ai/config.py
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    ollama_num_ctx: int = 8192
    request_timeout_seconds: float = 300.0
    max_retries: int = 2
```

- `str` is text. Host URLs and model tags are strings.
- `int` is a whole number (`8192`, `2`).
- `float` is a decimal (`300.0`).
- `bool` is `True` or `False`. Product flags use it:

```10:10:src/telecom_ai/schemas/product.py
    static_ip: bool = False
```

`None` means "no value". Optional fields use it:

```28:29:src/telecom_ai/schemas/service_order.py
    requested_completion_date: datetime | None = None
    notes: str | None = None
```

The `| None` union is covered in [08-type-hints-basics.md](08-type-hints-basics.md).

Useful string methods in this codebase:

```20:22:src/telecom_ai/llm/ollama_client.py
        self.host = (host or settings.ollama_host).rstrip("/")
        self.model = model or settings.ollama_model
        self.timeout = settings.request_timeout_seconds if timeout is None else timeout
```

`rstrip("/")` removes trailing slashes so `http://test:11434/` and `http://test:11434` produce the same `/api/chat` URL.

```57:58:src/telecom_ai/rag/qa.py
def _normalize_citation(raw: str) -> str:
    return raw.strip().strip("[]").strip()
```

`strip()` removes surrounding whitespace. `strip("[]")` removes leading or trailing square brackets, so `"[tmf/tmf641.md#0]"` becomes `"tmf/tmf641.md#0"`.

## Lists

A list is an ordered, mutable sequence.

```43:45:src/telecom_ai/rag/chunker.py
    chunks: list[Chunk] = []
    buffer: list[_Line] = []
    buffer_tokens = 0
```

`[]` is an empty list. Later, `buffer.append((line, headings))` adds an item at the end. `chunks.extend(...)` in the ingest CLI adds every chunk from one file onto a growing list.

Slicing takes a prefix:

```60:60:evals/qa_runner.py
    return any(cid in expected for cid in retrieved_ids[:k])
```

`retrieved_ids[:k]` is the first `k` ids — the top-k retrieval window used for hit-rate.

## Dictionaries

A dict maps keys to values.

```47:56:src/telecom_ai/llm/ollama_client.py
        payload: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "format": schema if schema is not None else "json",
            "options": {"num_ctx": self.num_ctx},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
```

This dict is the JSON body posted to Ollama. Nested dicts (`options`, each message) match the HTTP API shape. `data.get("models", [])` later in the same file reads a key and falls back to `[]` if it is missing.

RRF accumulates scores in a dict:

```43:44:src/telecom_ai/rag/retriever.py
    scores: dict[str, float] = {}
    first_seen: dict[str, int] = {}
```

`scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (rrf_k + rank)` adds to an existing score or starts from zero.

## Sets

A set is an unordered collection of unique items. Membership tests are fast.

```48:50:src/telecom_ai/rag/retriever.py
        seen_in_ranking: set[str] = set()
        rank = 0
        for doc_id in ranking:
```

If the same id appears twice in one ranking, the second copy is skipped. Citation validation also uses sets:

```63:65:src/telecom_ai/rag/qa.py
    allowed = set(valid_ids)
    cleaned: list[str] = []
    seen: set[str] = set()
```

`allowed` is the set of retrieved chunk ids. `seen` records citations already kept, so duplicates are dropped.

## Tuples

A tuple is an ordered, immutable sequence. Chunker lines are pairs:

```12:12:src/telecom_ai/rag/chunker.py
_Line = tuple[str, list[str]]
```

Each item is `(line_text, heading_titles)`. Eval scoring uses tuples of nested field names:

```20:24:evals/runner.py
SCORED_FIELDS = [
    ("customer", "full_name"),
    ("customer", "customer_type"),
    ("service_address", "line1"),
    ("service_address", "city"),
```

`("customer", "full_name")` is a path: look up `customer`, then `full_name`. Functions can return tuples:

```52:52:evals/runner.py
def _score_fields(actual: dict[str, Any], expected: dict[str, Any]) -> tuple[int, int]:
```

The caller unpacks: `matches, total = _score_fields(...)`.

## Choosing a collection

| Need | Type used here |
|---|---|
| Ordered items you will append to | `list` (`chunks`, `messages`) |
| Lookup by name | `dict` (Ollama payload, RRF scores) |
| Fast "have I seen this id?" | `set` (RRF, citations) |
| Fixed pair or path | `tuple` (`_Line`, `SCORED_FIELDS`) |

## Try this

In `src/telecom_ai/rag/store.py`, find one list, one dict, and one use of `zip`. What does each hold?

Hints: [../exercises.md](../exercises.md#01-basics03-data-types-and-collections).

## Further reading

- [Python tutorial: An informal introduction — numbers, strings, lists](https://docs.python.org/3/tutorial/introduction.html)
- [Python tutorial: Data structures](https://docs.python.org/3/tutorial/datastructures.html)
- [Library reference: Built-in types](https://docs.python.org/3/library/stdtypes.html)
- Next: [Control flow](04-control-flow.md)
