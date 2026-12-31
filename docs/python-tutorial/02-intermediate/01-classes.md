# Classes

A class is a blueprint for objects that bundle **data** and **behaviour**. Functions were enough for the chunker. The Ollama client, Chroma store, BM25 index, embedder, and hybrid retriever are classes because each one keeps state between calls.

## Defining a class and `__init__`

```12:23:src/telecom_ai/llm/ollama_client.py
class OllamaClient:
    def __init__(
        self,
        host: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        num_ctx: int | None = None,
    ) -> None:
        self.host = (host or settings.ollama_host).rstrip("/")
        self.model = model or settings.ollama_model
        self.timeout = settings.request_timeout_seconds if timeout is None else timeout
        self.num_ctx = settings.ollama_num_ctx if num_ctx is None else num_ctx
```

- `class OllamaClient:` starts the definition.
- `__init__` runs when you write `OllamaClient()` or `OllamaClient(model="llama3.1:8b")`.
- `self` is the new instance. Assigning `self.host` stores configuration on that instance.
- Missing arguments fall back to [settings](05-pydantic-settings.md).

Create and use one:

```python
client = OllamaClient()
# later, inside async code:
# names = await client.health()
```

## Methods use instance state

```41:51:src/telecom_ai/llm/ollama_client.py
    async def generate_json(
        self,
        system: str,
        user: str,
        schema: dict[str, Any] | None = None,
    ) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "format": schema if schema is not None else "json",
            "options": {"num_ctx": self.num_ctx},
```

`generate_json` reads `self.model` and `self.num_ctx` rather than asking the caller to pass them every time. That is the point of instance state.

HTTP details live in [11-httpx.md](11-httpx.md) and [03-advanced/01-async-await.md](../03-advanced/01-async-await.md).

## Private attributes by convention

```28:30:src/telecom_ai/rag/bm25_index.py
    def __init__(self, chunk_ids: Sequence[str] = (), bm25: Any = None) -> None:
        self._chunk_ids: list[str] = list(chunk_ids)
        self._bm25: Any = bm25
```

A leading underscore means "internal". Callers use `query()`, `count()`, `save()`, and `load()`, not `_bm25`. Tests sometimes inspect internals (`embedder._model`); production code generally does not.

## Classmethods as alternative constructors

```32:34:src/telecom_ai/rag/bm25_index.py
    @classmethod
    def build(cls, chunks: Sequence[Chunk]) -> BM25Index:
        """Construct an index from chunks using the module tokeniser.
```

`@classmethod` receives the class as `cls` instead of an instance as `self`. `BM25Index.build(chunks)` returns a new index. `BM25Index.load(path)` is the same idea for reading from disk.

The retriever offers a disk constructor too:

```137:144:src/telecom_ai/rag/retriever.py
    @classmethod
    def from_disk(
        cls,
        chroma_path: Path = DEFAULT_CHROMA_PATH,
        bm25_path: Path | None = None,
        model_name: str | None = None,
    ) -> HybridRetriever:
        """Convenience constructor that loads persisted indices from disk."""
```

`kb-ask` calls `HybridRetriever.from_disk(...)` rather than wiring `Store`, `BM25Index`, and `Embedder` by hand.

Decorators such as `@classmethod` are explained in [08-decorators.md](08-decorators.md).

## Inheritance in tests

Production classes are mostly standalone. Tests subclass them to stub expensive behaviour:

```20:26:tests/test_retriever.py
class _StubEmbedder(Embedder):
    """Deterministic offline embedder mapping text -> fixed vectors."""

    def __init__(self, vectors: dict[str, list[float]]) -> None:
        super().__init__(model_name="stub")
        self._vectors = vectors
        self.calls: list[list[str]] = []
```

- `_StubEmbedder` **is an** `Embedder`.
- `super().__init__(...)` runs the parent constructor.
- Overriding `encode` returns fixed vectors so tests never download MiniLM.

`_FakeRetriever` in `tests/test_qa_prompt.py` subclasses `HybridRetriever` and overrides `retrieve` without calling `super().__init__`, because the stub never uses the store.

## Composition

`HybridRetriever` **has a** store, a BM25 index, and an embedder:

```67:79:src/telecom_ai/rag/retriever.py
    def __init__(
        self,
        store: Store,
        bm25: BM25Index,
        embedder: Embedder,
        rrf_k: int = 60,
    ) -> None:
        if rrf_k <= 0:
            raise ValueError("rrf_k must be positive")
        self._store = store
        self._bm25 = bm25
        self._embedder = embedder
        self.rrf_k = rrf_k
```

The retriever does not inherit from those classes. It holds them and delegates. That is composition, and it is how hybrid search is assembled.

## Try this

Open `src/telecom_ai/rag/store.py`. List the methods on `Store`. Which ones change persistent state, and which ones only read?

Hints: [../exercises.md](../exercises.md#02-intermediate01-classes).

## Further reading

- [Python tutorial: Classes](https://docs.python.org/3/tutorial/classes.html)
- [Python tutorial: Inheritance](https://docs.python.org/3/tutorial/classes.html#inheritance)
- [Library reference: `classmethod`](https://docs.python.org/3/library/functions.html#classmethod)
- Next: [Dataclasses](02-dataclasses.md)
