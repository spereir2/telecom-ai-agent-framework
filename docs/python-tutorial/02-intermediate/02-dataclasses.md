# Dataclasses

A dataclass is a class whose main job is to hold fields. The `@dataclass` decorator writes `__init__`, `__repr__`, and `__eq__` for you. This project uses dataclasses for RAG records and eval results. Validated domain objects use Pydantic instead; see [03-pydantic-models.md](03-pydantic-models.md).

## A mutable record: `Chunk`

```15:21:src/telecom_ai/rag/chunker.py
@dataclass
class Chunk:
    id: str  # "<rel_path>#<index>"
    text: str
    source: str  # relative path from corpus root
    headings: list[str] = field(default_factory=list)
    index: int = 0
```

- `@dataclass` reads the annotated fields and generates a constructor: `Chunk(id=..., text=..., source=...)`.
- `headings: list[str] = field(default_factory=list)` gives each instance its **own** empty list. A bare default of `[]` would be shared, which is the mutable-default bug from [01-basics/02-functions.md](../01-basics/02-functions.md).
- `index: int = 0` is an ordinary default.

Because the dataclass generates `__eq__`, tests can write `assert actual == expected` after a store round-trip:

```134:136:tests/test_embeddings_store.py
    for expected in chunks:
        actual = store.get(expected.id)
        assert actual == expected
```

Two `Chunk` objects are equal when all fields are equal.

## Another record: `RetrievedChunk`

```21:27:src/telecom_ai/rag/retriever.py
@dataclass
class RetrievedChunk:
    id: str
    text: str
    score: float
    source: str
    headings: list[str] = field(default_factory=list)
```

This is a `Chunk` plus a retrieval `score`. The QA prompt builder reads `.id`, `.source`, `.headings`, and `.text`.

## Frozen dataclass: `IngestStats`

```28:34:src/telecom_ai/rag/cli.py
@dataclass(frozen=True)
class IngestStats:
    files: int
    chunks: int
    elapsed_seconds: float
    chroma_path: Path
    bm25_path: Path
```

`frozen=True` makes instances immutable. After `ingest_corpus` returns, callers can print the stats but cannot reassign `stats.chunks`. Frozen dataclasses are a good fit for "result of a completed operation".

## Eval result rows

```33:40:evals/runner.py
@dataclass
class CaseResult:
    case_id: str
    schema_valid: bool
    field_matches: int
    field_total: int
    latency_ms: float
    error: str | None
```

The M1 harness builds one `CaseResult` per dataset line. Later it stores `r.__dict__` in the JSON summary — a plain dict of the dataclass fields.

M2 uses a wider row and converts with `dataclasses.asdict`:

```282:282:evals/qa_runner.py
    summary["cases"] = [asdict(r) for r in results]
```

`asdict` recursively turns the dataclass into a dict suitable for `json.dumps`.

## Dataclass versus Pydantic versus plain class

| Kind | Used for | Validation |
|---|---|---|
| `@dataclass` | Internal records (`Chunk`, eval rows) | Types are hints only |
| Pydantic `BaseModel` | LLM I/O and `ServiceOrder` | Runtime validation and JSON schema |
| Ordinary class | Clients and indexes with behaviour | Constructor checks such as `rrf_k > 0` |

`Chunk` is trusted because this codebase created it. `ServiceOrder` is untrusted because a language model created the JSON.

## Try this

Create a `Chunk` in a Python REPL after installing the package. Print it, change `.text`, and compare two chunks with `==`. Then try the same assignment on `IngestStats` and observe the error.

Hints: [../exercises.md](../exercises.md#02-intermediate02-dataclasses).

## Further reading

- [Library reference: `dataclasses`](https://docs.python.org/3/library/dataclasses.html)
- [PEP 557: Data Classes](https://peps.python.org/pep-0557/)
- Next: [Pydantic models](03-pydantic-models.md)
