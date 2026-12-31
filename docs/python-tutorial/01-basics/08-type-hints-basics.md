# Type hints basics

Type hints annotate parameters, returns, and variables. Python does not enforce them at runtime. **mypy** does, and this repository runs mypy in strict mode.

## Why this project annotates everything

```53:56:pyproject.toml
[tool.mypy]
python_version = "3.12"
strict = true
files = ["src", "tests", "evals"]
```

`strict = true` means missing annotations are errors. Public functions in `src/`, `tests/`, and `evals/` therefore carry hints. Tests disable one strict flag for untyped pytest decorators:

```58:60:pyproject.toml
[[tool.mypy.overrides]]
module = "tests.*"
disallow_untyped_decorators = false
```

## Everyday annotations

```12:16:src/telecom_ai/cli.py
def main(
    text: str = typer.Argument(..., help="Natural-language service order"),
    model: str | None = typer.Option(None, "--model", "-m", help="Override Ollama model tag"),
) -> None:
    """Parse a natural-language order into a validated ServiceOrder JSON."""
```

- `text: str` — the argument is a string.
- `model: str | None` — a string or `None`. The `|` union syntax is [PEP 604](https://peps.python.org/pep-0604/).
- `-> None` — the function returns nothing useful; it prints JSON.

Collections use built-in generics (Python 3.9+):

```25:25:src/telecom_ai/llm/ollama_client.py
    async def health(self) -> list[str]:
```

`list[str]` is a list of strings. Older code wrote `List[str]` from `typing`; this repo uses the modern form.

```43:43:src/telecom_ai/rag/retriever.py
    scores: dict[str, float] = {}
```

`dict[str, float]` maps chunk ids to scores.

## Variables and `Any`

Sometimes the type is a third-party object mypy cannot see. Embeddings stores the lazy model as `Any`:

```27:27:src/telecom_ai/rag/embeddings.py
        self._model: Any = None
```

`Any` opts out of checking for that attribute. The mypy config also ignores missing stubs for `chromadb`, `sentence_transformers`, and `rank_bm25`:

```62:71:pyproject.toml
[[tool.mypy.overrides]]
module = [
    "chromadb",
    "chromadb.*",
    "sentence_transformers",
    "sentence_transformers.*",
    "rank_bm25",
    "rank_bm25.*",
]
ignore_missing_imports = true
```

Prefer precise types when you can. `Any` is a last resort for untyped libraries.

## Annotating after assignment

```100:100:src/telecom_ai/rag/retriever.py
        scored_ids: list[tuple[str, float]]
```

The variable is declared before the `if` / `elif` / `else` that assigns it. Each branch then assigns a list of `(chunk_id, score)` pairs. Without the annotation, mypy would still infer a type, but the explicit hint documents the contract of all three modes.

## `from __future__ import annotations`

Covered briefly in [01-modules-packages-and-imports.md](01-modules-packages-and-imports.md): postponed annotations let you mention types that are defined later, and they keep annotation evaluation cheap.

M1 modules such as `cli.py` and `structured.py` omit the future import and still use modern syntax, because the project requires Python 3.12:

```8:8:pyproject.toml
requires-python = ">=3.12"
```

## What comes next

Intermediate typing — `Sequence`, `Mapping`, `Callable`, PEP 695 generics — is in [02-intermediate/06-typing.md](../02-intermediate/06-typing.md). Pydantic uses hints as the schema itself; see [02-intermediate/03-pydantic-models.md](../02-intermediate/03-pydantic-models.md).

## Try this

Pick `chunk_document` in `src/telecom_ai/rag/chunker.py`. Write down the type of every parameter and of the return value. Then find one variable annotation inside the function body.

Hints: [../exercises.md](../exercises.md#01-basics08-type-hints-basics).

## Further reading

- [Python tutorial: Type hints (typing module intro in HOWTOs)](https://docs.python.org/3/library/typing.html)
- [typing — Support for type hints](https://docs.python.org/3/library/typing.html)
- [PEP 484: Type hints](https://peps.python.org/pep-0484/)
- [PEP 604: Allow writing union types as X | Y](https://peps.python.org/pep-0604/)
- [mypy: Getting started](https://mypy.readthedocs.io/en/stable/getting_started.html)
- Next folder: [02-intermediate](../02-intermediate/README.md)
