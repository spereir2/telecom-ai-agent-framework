# 02 — Intermediate

These chapters assume you can read the [basics](../01-basics/README.md). They cover the libraries and language features that give this project its shape: classes, dataclasses, Pydantic, settings, typing, pytest, and the CLI.

Logging is omitted on purpose: this repository never imports the `logging` module. Failures travel as exceptions or CLI messages.

| Chapter | File | You will learn |
|---|---|---|
| 1 | [01-classes.md](01-classes.md) | Classes, `__init__`, instance state, and classmethods. |
| 2 | [02-dataclasses.md](02-dataclasses.md) | `@dataclass` records such as `Chunk` and `IngestStats`. |
| 3 | [03-pydantic-models.md](03-pydantic-models.md) | Pydantic v2 models, `Field`, validators, and JSON round-trips. |
| 4 | [04-enums.md](04-enums.md) | `StrEnum` for service types, order states, and retriever modes. |
| 5 | [05-pydantic-settings.md](05-pydantic-settings.md) | Environment-driven `Settings` with the `TELECOM_AI_` prefix. |
| 6 | [06-typing.md](06-typing.md) | `Sequence`, `Mapping`, `Callable`, `Annotated`, and PEP 695 generics. |
| 7 | [07-context-managers.md](07-context-managers.md) | `with` / `async with` for HTTP clients and files. |
| 8 | [08-decorators.md](08-decorators.md) | `@classmethod`, Pydantic validators, Typer commands, pytest fixtures. |
| 9 | [09-iterators.md](09-iterators.md) | `zip`, `reversed`, `iter` / `next`, and `pairwise`. |
| 10 | [10-pathlib-json-regex-pickle.md](10-pathlib-json-regex-pickle.md) | Paths, JSON/JSONL, regular expressions, and pickle. |
| 11 | [11-httpx.md](11-httpx.md) | Async HTTP to Ollama, timeouts, and mock transports. |
| 12 | [12-typer-and-rich.md](12-typer-and-rich.md) | CLI arguments, options, and coloured output. |
| 13 | [13-pytest.md](13-pytest.md) | Tests, fixtures, monkeypatch, tmp_path, and async tests. |

Next: [03-advanced](../03-advanced/README.md).

Back to the [tutorial home](../README.md).
