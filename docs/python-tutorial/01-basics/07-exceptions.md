# Exceptions

An exception is an error object that interrupts normal flow. Callers can catch it, wrap it, or let it propagate. This project defines a small family of custom exceptions and uses built-in ones such as `ValueError` for bad arguments.

## Raising built-in exceptions

```35:38:src/telecom_ai/rag/chunker.py
    if max_tokens <= 0:
        raise ValueError("max_tokens must be positive")
    if not 0 <= overlap_tokens < max_tokens:
        raise ValueError("overlap_tokens must be non-negative and less than max_tokens")
```

`raise ValueError(...)` stops the function. Tests assert that this happens:

```115:116:tests/test_chunker.py
    with pytest.raises(ValueError):
        chunk_document(path, tmp_path, max_tokens=0)
```

`FileNotFoundError` is used when a required path is missing:

```40:41:src/telecom_ai/rag/cli.py
    if not root.is_dir():
        raise FileNotFoundError(f"Corpus directory not found: {corpus_root}")
```

## Custom exception classes

```8:9:src/telecom_ai/llm/ollama_client.py
class OllamaError(RuntimeError):
    pass
```

`OllamaError` is a new type that inherits from `RuntimeError`. `pass` means the class adds no extra behaviour; the type itself is the signal. Callers can write `except OllamaError` without catching every `RuntimeError`.

```9:10:src/telecom_ai/llm/structured.py
class StructuredOutputError(RuntimeError):
    pass
```

This is raised after the retry budget is exhausted:

```43:43:src/telecom_ai/llm/structured.py
    raise StructuredOutputError(f"Failed after {retries + 1} attempts: {last_error}")
```

Citation failures subclass that type:

```27:28:src/telecom_ai/rag/qa.py
class CitationError(StructuredOutputError):
    """Raised when an LLM answer cites chunk IDs not present in the retrieved set."""
```

Because `CitationError` **is a** `StructuredOutputError`, code that catches the parent also catches citation failures. The QA layer re-raises a more specific type when the retry loop's message mentions unresolved citations. See [03-advanced/07-cited-qa.md](../03-advanced/07-cited-qa.md).

## Catching and chaining

```27:34:src/telecom_ai/llm/ollama_client.py
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0)) as client:
                resp = await client.get(f"{self.host}/api/tags")
        except httpx.HTTPError as exc:
            raise OllamaError(
                f"Could not reach Ollama at {self.host}: {exc}. "
                "Ensure Ollama is running (e.g. `make up` or `ollama serve`)."
            ) from exc
```

- `except httpx.HTTPError as exc` binds the original error to `exc`.
- `raise OllamaError(...) from exc` raises a domain error **and** keeps the original as `__cause__`. Tracebacks then show both the HTTP failure and the friendlier Ollama message.

The CLI catches several types at the boundary and turns them into a non-zero exit:

```162:164:src/telecom_ai/rag/cli.py
    except (OllamaError, StructuredOutputError, ValueError) as exc:
        _err_console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(code=1) from exc
```

`typer.Exit` is Typer's way to stop the command. See [02-intermediate/12-typer-and-rich.md](../02-intermediate/12-typer-and-rich.md).

## Catching a tuple of types

```36:36:src/telecom_ai/llm/structured.py
        except (json.JSONDecodeError, ValidationError, OllamaError) as exc:
```

One handler covers invalid JSON, schema validation failure, and transport errors. All three are treated as "try again with the error in the prompt".

## Converting one exception into another

Pydantic validators only turn `ValueError` and `AssertionError` into `ValidationError`. Citation checking therefore wraps `CitationError`:

```93:98:src/telecom_ai/rag/qa.py
            try:
                validated = validate_citations(self, valid_ids)
            except CitationError as exc:
                # Pydantic only converts ValueError/AssertionError into ValidationError,
                # which lets coerce_to_model retry with the error appended to the prompt.
                raise ValueError(str(exc)) from exc
```

The retry loop in `coerce_to_model` already catches `ValidationError`, so this conversion is what makes hallucinated citations retryable.

## `try` without swallowing

The structured-output loop stores the last error and continues. After the loop, it raises. Nothing is silently ignored. Empty `except:` clauses do not appear in this repository.

## Try this

List every custom exception class in `src/telecom_ai/`. For each, name its parent class and one place it is raised.

Hints: [../exercises.md](../exercises.md#01-basics07-exceptions).

## Further reading

- [Python tutorial: Errors and exceptions](https://docs.python.org/3/tutorial/errors.html)
- [Python tutorial: User-defined exceptions](https://docs.python.org/3/tutorial/errors.html#user-defined-exceptions)
- [Library reference: Built-in exceptions](https://docs.python.org/3/library/exceptions.html)
- [PEP 3134: Exception chaining](https://peps.python.org/pep-3134/)
- Next: [Type hints basics](08-type-hints-basics.md)
