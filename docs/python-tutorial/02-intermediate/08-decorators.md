# Decorators

A decorator is a callable written `@name` above a function or class. It takes the function (or class) and returns a replacement, usually with extra behaviour. This project uses decorators from the standard library, Pydantic, Typer, and pytest. It does not define custom decorator functions.

## `@dataclass`

```15:16:src/telecom_ai/rag/chunker.py
@dataclass
class Chunk:
```

`@dataclass` rewrites the class to add a constructor and comparison methods. Details are in [02-dataclasses.md](02-dataclasses.md). `@dataclass(frozen=True)` passes an argument to the decorator.

## `@classmethod`

```32:33:src/telecom_ai/rag/bm25_index.py
    @classmethod
    def build(cls, chunks: Sequence[Chunk]) -> BM25Index:
```

The decorator turns a plain function into a method that receives the class as `cls`. Stacked with other decorators, order matters: Pydantic's field validator sits above `@classmethod` in this file:

```31:33:src/telecom_ai/schemas/common.py
    @field_validator("country_code")
    @classmethod
    def upper_country(cls, v: str) -> str:
```

In Pydantic v2, `@field_validator` implies a classmethod, and the code still writes `@classmethod` explicitly for clarity.

## `@model_validator`

```91:93:src/telecom_ai/rag/qa.py
        @model_validator(mode="after")
        def _check_citations(self) -> _ValidatedAnswer:
            try:
```

`mode="after"` runs the validator once the `Answer` fields have been parsed. The method returns the model instance. Citation enforcement is covered in [03-advanced/07-cited-qa.md](../03-advanced/07-cited-qa.md).

## Typer commands

```23:23:src/telecom_ai/rag/cli.py
app = typer.Typer(name="kb", add_completion=False)
```

```91:92:src/telecom_ai/rag/cli.py
@app.command("ingest")
def _ingest_cmd(
```

`@app.command("ingest")` registers `_ingest_cmd` as the `ingest` subcommand of the Typer app. `ask` and `show` are registered the same way. The console-script wrappers then call `typer.run(_ingest_cmd)` so each installed command is a single function. See [12-typer-and-rich.md](12-typer-and-rich.md).

## pytest fixtures

```39:40:tests/test_ollama_client.py
@pytest.fixture
def patched_client(monkeypatch: pytest.MonkeyPatch) -> Callable[[list[str]], OllamaClient]:
```

`@pytest.fixture` marks a function whose return value can be requested by name in a test:

```56:57:tests/test_ollama_client.py
async def test_generate_json_success(patched_client: Callable[[list[str]], OllamaClient]) -> None:
    client = patched_client([json.dumps(_valid_order_payload())])
```

pytest sees the parameter `patched_client`, runs the fixture, and passes the result in. More in [13-pytest.md](13-pytest.md).

## What a decorator call looks like without `@`

These two snippets are equivalent in spirit:

```python
@app.command("ingest")
def _ingest_cmd(...):
    ...
```

```python
def _ingest_cmd(...):
    ...
_ingest_cmd = app.command("ingest")(_ingest_cmd)
```

The `@` form is just syntax for "call the decorator and rebind the name".

## Try this

List every decorator used under `src/telecom_ai/`. Group them by the library that provides them (dataclasses, Pydantic, Typer).

Hints: [../exercises.md](../exercises.md#02-intermediate08-decorators).

## Further reading

- [Python tutorial: Decorators (primer in glossary / PEP)](https://docs.python.org/3/glossary.html#term-decorator)
- [PEP 318: Decorators for functions and methods](https://peps.python.org/pep-0318/)
- [Pydantic validators](https://docs.pydantic.dev/latest/concepts/validators/)
- [Typer commands](https://typer.tiangolo.com/tutorial/commands/)
- [pytest fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html)
- Next: [Iterators](09-iterators.md)
