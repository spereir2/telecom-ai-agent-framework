# Functions

A function is a named block of code. This project uses plain functions for helpers and methods on classes when behaviour needs stored state. Classes arrive in [02-intermediate/01-classes.md](../02-intermediate/01-classes.md).

## Defining and calling

```79:81:src/telecom_ai/rag/chunker.py
def _token_count(line: str) -> int:
    """Approximate token count via whitespace splitting."""
    return len(line.split())
```

- `def _token_count(line: str)` names the function and its parameter.
- `-> int` is a type hint: it returns an integer. See [08-type-hints-basics.md](08-type-hints-basics.md).
- The docstring explains the contract. [PEP 257](https://peps.python.org/pep-0257/) describes that convention.
- `line.split()` breaks the string on whitespace; `len(...)` counts the pieces.
- `return` sends a value back to the caller.

The leading underscore is a convention: `_token_count` is meant for use inside `chunker.py`. Python does not enforce that.

Call it as `_token_count("Hello world")`, which returns `2`.

## Parameters, defaults, and keyword-only arguments

```24:29:src/telecom_ai/rag/chunker.py
def chunk_document(
    path: Path,
    corpus_root: Path,
    max_tokens: int = 512,
    overlap_tokens: int = 64,
) -> list[Chunk]:
```

`path` and `corpus_root` are required. `max_tokens` and `overlap_tokens` have defaults, so callers may omit them: `chunk_document(path, corpus_root)`.

A bare `*` makes every following parameter **keyword-only**:

```46:53:src/telecom_ai/rag/cli.py
def ingest_corpus(
    corpus_root: Path = Path("corpus"),
    chroma_path: Path = Path(".chroma"),
    *,
    embedder: Embedder | None = None,
    max_tokens: int = 512,
    overlap_tokens: int = 64,
) -> IngestStats:
```

You must write `ingest_corpus(embedder=my_embedder)`, not pass `embedder` as a third positional argument. That keeps long call sites readable. [PEP 3102](https://peps.python.org/pep-3102/) introduced keyword-only parameters.

The same `*` appears on the QA helpers:

```107:113:src/telecom_ai/rag/qa.py
async def generate_cited_answer(
    question: str,
    chunks: Sequence[RetrievedChunk],
    *,
    client: OllamaClient | None = None,
    max_retries: int | None = None,
) -> Answer:
```

`question` and `chunks` can be positional. `client` and `max_retries` must be named.

## `None` defaults instead of mutable defaults

A default of `[]` would be shared across calls. This codebase uses `None` and then substitutes a real object inside the function:

```25:26:src/telecom_ai/llm/structured.py
    client = client or OllamaClient()
    retries = settings.max_retries if max_retries is None else max_retries
```

- `client or OllamaClient()` means: if `client` is `None` (or another falsy value), construct a default client.
- `if max_retries is None` is stricter: it only replaces a missing value, so a caller can pass `max_retries=0`.

Pydantic fields use `Field(default_factory=...)` for the same reason; see [02-intermediate/03-pydantic-models.md](../02-intermediate/03-pydantic-models.md).

## Nested functions

A function can be defined inside another function. The CLI uses that so an `async` helper can close over local variables:

```19:27:src/telecom_ai/cli.py
    async def _run() -> ServiceOrder:
        return await coerce_to_model(
            ServiceOrder,
            system=SYSTEM_PROMPT,
            user=build_user_prompt(text),
            client=client,
        )

    result = asyncio.run(_run())
```

`_run` lives inside `main`. It can see `text` and `client` from the enclosing scope. `asyncio.run` needs a coroutine, and a nested `async def` is the smallest way to provide one. See [03-advanced/01-async-await.md](../03-advanced/01-async-await.md).

Tests nest functions too, to capture a mock transport:

```32:36:tests/test_ollama_client.py
    def handler(request: httpx.Request) -> httpx.Response:
        content = next(iterator)
        return httpx.Response(200, json={"message": {"content": content}})

    return httpx.MockTransport(handler)
```

`handler` closes over `iterator`. Each HTTP call consumes the next canned response.

## Lambdas

A `lambda` is a tiny anonymous function. BM25 uses one as a sort key:

```63:63:src/telecom_ai/rag/bm25_index.py
        scored.sort(key=lambda item: (-item[2], item[0]))
```

Each `item` is `(index, chunk_id, score)`. The lambda returns `(-score, index)`, so higher scores sort first, and ties fall back to corpus order.

RRF does the same:

```60:60:src/telecom_ai/rag/retriever.py
    ordered = sorted(scores.items(), key=lambda item: (-item[1], first_seen[item[0]]))
```

## `*args` and `**kwargs`

`*args` collects extra positional arguments; `**kwargs` collects extra keyword arguments. Production code here rarely needs them. Tests do, when they wrap `httpx.AsyncClient.__init__`:

```46:48:tests/test_ollama_client.py
        def patched_init(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            kwargs["transport"] = transport
            original_init(self, *args, **kwargs)
```

The patched constructor injects a fake transport, then forwards everything else to the real `__init__`. See [02-intermediate/13-pytest.md](../02-intermediate/13-pytest.md).

## Try this

Find three functions in `src/telecom_ai/rag/qa.py`. For each one, write down its parameters, return type, and whether any argument is keyword-only.

Hints: [../exercises.md](../exercises.md#01-basics02-functions).

## Further reading

- [Python tutorial: Defining functions](https://docs.python.org/3/tutorial/controlflow.html#defining-functions)
- [Python tutorial: More on defining functions](https://docs.python.org/3/tutorial/controlflow.html#more-on-defining-functions)
- [PEP 3102: Keyword-only arguments](https://peps.python.org/pep-3102/)
- [PEP 257: Docstring conventions](https://peps.python.org/pep-0257/)
- Next: [Data types and collections](03-data-types-and-collections.md)
