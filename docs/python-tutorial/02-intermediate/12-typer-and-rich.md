# Typer and Rich

**Typer** builds command-line interfaces from function signatures. **Rich** prints styled terminal output. Together they are the user interface of `nl-order` and the `kb-*` commands.

## A one-function CLI: `nl-order`

```12:16:src/telecom_ai/cli.py
def main(
    text: str = typer.Argument(..., help="Natural-language service order"),
    model: str | None = typer.Option(None, "--model", "-m", help="Override Ollama model tag"),
) -> None:
    """Parse a natural-language order into a validated ServiceOrder JSON."""
```

- `typer.Argument(...)` — a required positional argument. The `...` (Ellipsis) means "required".
- `typer.Option(None, "--model", "-m", ...)` — an optional flag with a short alias.
- The docstring becomes the `--help` text.

```31:32:src/telecom_ai/cli.py
def app() -> None:
    typer.run(main)
```

`typer.run(main)` parses `sys.argv` and calls `main`. The packaging entry point `nl-order = "telecom_ai.cli:app"` points at this function.

Output uses Rich's `print`:

```4:4:src/telecom_ai/cli.py
from rich import print as rprint
```

```28:28:src/telecom_ai/cli.py
    rprint(result.model_dump_json(indent=2))
```

Rich pretty-prints and can highlight JSON. The alias avoids shadowing built-in `print`.

## A multi-command app: `kb`

```23:25:src/telecom_ai/rag/cli.py
app = typer.Typer(name="kb", add_completion=False)
_console = Console()
_err_console = Console(stderr=True)
```

`typer.Typer` holds subcommands. Two Rich consoles send normal output to stdout and errors to stderr.

Each subcommand is a decorated function. `ask` shows the full option set:

```121:135:src/telecom_ai/rag/cli.py
@app.command("ask")
def _ask_cmd(
    question: str = typer.Argument(..., help="Question to answer"),
    k: int = typer.Option(5, "-k", "--k", help="Number of chunks to retrieve"),
    mode: Annotated[
        RetrieverMode,
        typer.Option("--mode", help="Retriever mode: bm25 | dense | hybrid"),
    ] = RetrieverMode.hybrid,
    chroma: str = typer.Option(".chroma", help="ChromaDB persist directory"),
    model: str | None = typer.Option(None, "--model", "-m", help="Override Ollama model tag"),
    embedding_model: str | None = typer.Option(
        None, "--embedding-model", help="Override sentence-transformers model name"
    ),
    as_json: bool = typer.Option(False, "--json", help="Emit raw Answer JSON"),
) -> None:
```

Boolean flags such as `--json` default to `False` and become `True` when present. Typer converts `k` to `int` automatically.

## Errors and exit codes

```143:147:src/telecom_ai/rag/cli.py
    except FileNotFoundError as exc:
        _err_console.print(
            f"[red]Error:[/red] {exc}\nRun 'make ingest' (or 'kb-ingest') to build the index first."
        )
        raise typer.Exit(code=1) from exc
```

`[red]Error:[/red]` is Rich markup. `typer.Exit(code=1)` ends the process with a failing status so scripts and CI can detect failure.

When printing model text, markup is turned off so square-bracket citations are not treated as styles:

```170:170:src/telecom_ai/rag/cli.py
    _console.print(answer.text, markup=False)
```

## Console-script wrappers

```203:212:src/telecom_ai/rag/cli.py
def ingest() -> None:
    typer.run(_ingest_cmd)


def ask() -> None:
    typer.run(_ask_cmd)


def show() -> None:
    typer.run(_show_cmd)
```

`pyproject.toml` points `kb-ingest` at `ingest`, and so on. Each installed command is a zero-argument callable. The grouped `app` remains available for tests and for `python -m telecom_ai.rag.cli ingest`.

## Testing with `CliRunner`

```9:14:tests/test_rag_cli.py
from typer.testing import CliRunner

from telecom_ai.rag.cli import app, discover_corpus_files, ingest_corpus
from telecom_ai.rag.embeddings import Embedder

runner = CliRunner()
```

```90:93:tests/test_rag_cli.py
    res = runner.invoke(app, ["ingest", "--corpus", str(corpus), "--chroma", str(chroma)])
    assert res.exit_code == 0, res.output
    assert "Ingested 3 file(s) -> 3 chunk(s)" in res.output
    assert (chroma / "bm25_index.pkl").is_file()
```

`CliRunner.invoke` runs the Typer app in-process with a fake argv list. `res.output` is the captured terminal text. No subprocess is required.

## argparse in evals

The eval harnesses use the standard library instead of Typer:

```126:128:evals/runner.py
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    args = parser.parse_args()
```

That is enough for a script with one required flag. The QA runner adds more options, including `choices=` for retriever mode.

## Try this

Run `nl-order --help` and `python -m telecom_ai.rag.cli ask --help`. Match each flag to the Typer parameter that defines it.

Hints: [../exercises.md](../exercises.md#02-intermediate12-typer-and-rich).

## Further reading

- [Typer tutorial](https://typer.tiangolo.com/tutorial/)
- [Typer arguments and options](https://typer.tiangolo.com/tutorial/arguments/)
- [Typer testing](https://typer.tiangolo.com/tutorial/testing/)
- [Rich console](https://rich.readthedocs.io/en/stable/console.html)
- Next: [pytest](13-pytest.md)
