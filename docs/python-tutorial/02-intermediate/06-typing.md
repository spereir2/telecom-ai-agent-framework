# Typing beyond the basics

[01-basics/08-type-hints-basics.md](../01-basics/08-type-hints-basics.md) covered `str`, `list[str]`, and `X | None`. This chapter covers the extra typing tools this repository actually uses. It does **not** use `Protocol`, `Literal`, or `TypedDict`.

## Abstract collections: `Sequence`, `Mapping`, `Collection`

`list[str]` means "exactly a list". `Sequence[str]` means "any ordered collection you can iterate and index" — list or tuple.

```36:36:src/telecom_ai/rag/embeddings.py
    def encode(self, texts: Sequence[str], batch_size: int = 64) -> list[list[float]]:
```

Callers may pass a list of chunk texts. The method only needs to iterate `texts` and call `len`, which sequences support.

```113:113:src/telecom_ai/rag/store.py
def _chunk_from_record(chunk_id: str, document: str, metadata: Mapping[str, Any]) -> Chunk:
```

`Mapping` is the read-only dict interface. The helper looks up keys; it does not mutate metadata.

```61:61:src/telecom_ai/rag/qa.py
def validate_citations(answer: Answer, valid_ids: Collection[str]) -> Answer:
```

`Collection` supports `in` and iteration. A `set`, `list`, or `frozenset` of ids all work. `generate_cited_answer` passes a `frozenset`.

These ABCs live in `collections.abc`:

```5:5:src/telecom_ai/rag/embeddings.py
from collections.abc import Sequence
```

## `Callable` for fixtures that return functions

```2:2:tests/test_ollama_client.py
from collections.abc import Callable
```

```40:40:tests/test_ollama_client.py
def patched_client(monkeypatch: pytest.MonkeyPatch) -> Callable[[list[str]], OllamaClient]:
```

The fixture returns a function. That function accepts `list[str]` (canned model responses) and returns an `OllamaClient`. Nested `Callable[[list[str]], OllamaClient]` is the type of "function from a list of strings to a client".

## `Annotated` for Typer metadata

```125:128:src/telecom_ai/rag/cli.py
    mode: Annotated[
        RetrieverMode,
        typer.Option("--mode", help="Retriever mode: bm25 | dense | hybrid"),
    ] = RetrieverMode.hybrid,
```

`Annotated[T, extra]` means "the type is still `T`, plus metadata". Typer reads `typer.Option(...)` from the annotation. mypy still treats `mode` as `RetrieverMode`. [PEP 593](https://peps.python.org/pep-0593/) introduced `Annotated`.

## PEP 695 generic functions

```13:19:src/telecom_ai/llm/structured.py
async def coerce_to_model[T: BaseModel](
    model_cls: type[T],
    system: str,
    user: str,
    client: OllamaClient | None = None,
    max_retries: int | None = None,
) -> T:
```

This is the modern generic syntax from [PEP 695](https://peps.python.org/pep-0695/):

- `T` is a type variable bounded by `BaseModel`.
- `model_cls: type[T]` is the class object, for example `ServiceOrder` or `Answer`.
- `-> T` says the return value is an instance of that same class.

Call `coerce_to_model(ServiceOrder, ...)` and mypy knows you get a `ServiceOrder` back, not a generic `BaseModel`. Pre-commit enables the matching mypy feature:

```30:30:.pre-commit-config.yaml
          - --enable-incomplete-feature=NewGenericSyntax
```

## `type[T]` and `frozenset`

`type[Answer]` appears on the dynamic subclass factory:

```87:87:src/telecom_ai/rag/qa.py
def _bound_answer_model(valid_ids: frozenset[str]) -> type[Answer]:
```

The function returns a **class**, not an instance. `frozenset[str]` is an immutable set, safe to close over inside the nested validator.

## `ClassVar` on test fakes

```16:16:tests/test_embeddings_store.py
    init_calls: ClassVar[list[str]] = []
```

`ClassVar` tells type checkers the attribute lives on the class, shared by all instances. The fake records every constructor call so tests can assert the real MiniLM model was loaded once.

## Keyword-only `*` and typed defaults

Typing and function syntax meet at keyword-only parameters, already shown in [01-basics/02-functions.md](../01-basics/02-functions.md). The hints after `*` are ordinary.

## Try this

In `src/telecom_ai/rag/qa.py`, find every use of `Sequence`, `Collection`, or `frozenset`. For each, say why a plain `list` would have been narrower than necessary.

Hints: [../exercises.md](../exercises.md#02-intermediate06-typing).

## Further reading

- [typing — Support for type hints](https://docs.python.org/3/library/typing.html)
- [collections.abc — Abstract base classes for containers](https://docs.python.org/3/library/collections.abc.html)
- [PEP 585: Type hinting generics in standard collections](https://peps.python.org/pep-0585/)
- [PEP 593: Flexible function and variable annotations](https://peps.python.org/pep-0593/)
- [PEP 695: Type parameter syntax](https://peps.python.org/pep-0695/)
- Next: [Context managers](07-context-managers.md)
