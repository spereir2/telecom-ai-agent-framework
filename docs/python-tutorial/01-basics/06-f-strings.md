# f-strings

An f-string is a string literal prefixed with `f`. Expressions inside `{...}` are evaluated and inserted. This project uses f-strings for chunk ids, prompts, URLs, and error messages.

## Basic interpolation

```103:103:src/telecom_ai/rag/chunker.py
            id=f"{source}#{len(chunks)}",
```

If `source` is `"tmf/tmf641-service-ordering.md"` and two chunks already exist, the id is `tmf/tmf641-service-ordering.md#2`. Deterministic ids are how citations such as `[tmf/tmf641-service-ordering.md#2]` resolve later.

```29:29:src/telecom_ai/llm/ollama_client.py
                resp = await client.get(f"{self.host}/api/tags")
```

`self.host` is inserted in front of the path. The same pattern builds `{self.host}/api/chat`.

## Format specifiers

```64:65:src/telecom_ai/llm/ollama_client.py
                f"Ollama request to {self.host} timed out after {self.timeout:.0f}s "
                f"(model={self.model}, num_ctx={self.num_ctx})."
```

`{self.timeout:.0f}` formats the float with zero digits after the decimal point, so `15.0` becomes `15`. Adjacent string literals in parentheses concatenate, which is why the message is split across two f-strings.

Ingest prints elapsed time to two decimal places:

```115:118:src/telecom_ai/rag/cli.py
    _console.print(
        f"Ingested {stats.files} file(s) -> {stats.chunks} chunk(s) "
        f"into {stats.chroma_path} ({stats.elapsed_seconds:.2f}s)"
    )
```

## Multi-line prompts

```50:54:src/telecom_ai/rag/qa.py
    return (
        f"Context chunks:\n\n{context_block}\n\n"
        f"Question: {question.strip()}\n\n"
        "Respond with JSON matching the Answer schema."
    )
```

`\n` is a newline. The last string is a plain literal; it needs no `f` prefix because it has no `{...}` fields.

The retry loop appends the validation error to the original user text:

```38:41:src/telecom_ai/llm/structured.py
            current_user = (
                f"{user}\n\nYour previous response was invalid: {exc}\n"
                f"Return ONLY a JSON object matching the provided schema."
            )
```

`{exc}` calls `str(exc)`, so the model sees the JSON or Pydantic error from the previous attempt.

## f-strings inside comprehensions

```31:31:tests/test_chunker.py
    content = "\n".join(f"paragraph {i}" for i in range(5))
```

Each `i` becomes `paragraph 0`, `paragraph 1`, and so on.

Few-shot examples are joined the same way:

```54:58:src/telecom_ai/prompts/order_intake.py
def build_user_prompt(natural_language_order: str) -> str:
    examples = "\n\n".join(
        f"Example input: {ex['input']}\nExample output: {ex['output']}" for ex in FEW_SHOT_EXAMPLES
    )
    return f"{examples}\n\nNow convert this request:\n{natural_language_order}"
```

`{ex['output']}` inserts the dict; Python converts it with `str()`, which is acceptable here because the few-shot block is instructional text for the model, not machine-parsed JSON.

## Debugging with `!r`

```77:77:src/telecom_ai/llm/ollama_client.py
            raise OllamaError(f"Unexpected response shape: {data!r}")
```

`!r` uses `repr()` instead of `str()`. For a dict, that shows quotes and structure, which helps when Ollama returns an unexpected payload.

## Raw strings versus f-strings

Regex patterns use raw strings so backslashes stay literal:

```9:9:src/telecom_ai/rag/chunker.py
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
```

The `r` prefix is unrelated to f-strings. You can combine them (`rf"..."`), but this codebase does not.

## Try this

Find three f-strings in `src/telecom_ai/rag/cli.py`. For each, name the values being interpolated and whether a format specifier is used.

Hints: [../exercises.md](../exercises.md#01-basics06-f-strings).

## Further reading

- [Python tutorial: Formatted string literals](https://docs.python.org/3/tutorial/inputoutput.html#formatted-string-literals)
- [Library reference: Format specification mini-language](https://docs.python.org/3/library/string.html#format-specification-mini-language)
- [PEP 498: Literal string interpolation](https://peps.python.org/pep-0498/)
- Next: [Exceptions](07-exceptions.md)
