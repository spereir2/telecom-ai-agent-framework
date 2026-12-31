# Walkthrough: `nl-order` from text to `ServiceOrder`

This tour follows the M1 smoke test:

```bash
nl-order "I'd like 500Mbps FTTH for 12 Baker Street, London W1U 6TS, account holder Jane Doe, jane@example.com"
```

Ollama must be running (`make up`). The walkthrough itself is about the Python path.

## 1. The console script starts `telecom_ai.cli:app`

`pyproject.toml` maps `nl-order` to `telecom_ai.cli:app`.

```31:36:src/telecom_ai/cli.py
def app() -> None:
    typer.run(main)


if __name__ == "__main__":
    app()
```

`typer.run(main)` parses the positional order text and optional `--model`.

## 2. `main` builds a client and a nested coroutine

```12:27:src/telecom_ai/cli.py
def main(
    text: str = typer.Argument(..., help="Natural-language service order"),
    model: str | None = typer.Option(None, "--model", "-m", help="Override Ollama model tag"),
) -> None:
    """Parse a natural-language order into a validated ServiceOrder JSON."""
    client = OllamaClient(model=model) if model else None

    async def _run() -> ServiceOrder:
        return await coerce_to_model(
            ServiceOrder,
            system=SYSTEM_PROMPT,
            user=build_user_prompt(text),
            client=client,
        )

    result = asyncio.run(_run())
```

- If `--model` was omitted, `client` is `None` and `coerce_to_model` constructs `OllamaClient()` from settings.
- `build_user_prompt(text)` prepends the two few-shot examples from `src/telecom_ai/prompts/order_intake.py`.
- `SYSTEM_PROMPT` is the order-intake policy in the same module.
- `asyncio.run` executes the async work; see [../03-advanced/01-async-await.md](../03-advanced/01-async-await.md).

## 3. `coerce_to_model` exports the schema and calls Ollama

File: `src/telecom_ai/llm/structured.py`, function `coerce_to_model`.

1. `schema = ServiceOrder.model_json_schema()` — Pydantic walks `ServiceOrder`, `Customer`, `ServiceAddress`, `Product`, `RequestedBandwidth`, and the enums.
2. `await client.generate_json(...)` posts to `/api/chat` with `format` set to that schema.
3. `OllamaClient.generate_json` in `src/telecom_ai/llm/ollama_client.py` sends system + user messages, `stream: False`, and `options.num_ctx`.
4. The assistant `content` string is returned.

Host, model, timeout, and context window come from `src/telecom_ai/config.py` unless the constructor overrode them.

## 4. Parse and validate

Still inside `coerce_to_model`:

- `json.loads(raw)` turns the string into a dict.
- `ServiceOrder.model_validate(data)` checks required fields, enum values, email format, bandwidth `gt=0`, postcode length, and nested models.
- `ServiceAddress.upper_country` uppercases `country_code`.
- Missing `order_id`, `state`, and `created_at` are filled by default factories (`ord_...`, `draft`, UTC now).

If JSON or validation fails, the loop rewrites the user prompt with the error and tries again, up to `max_retries + 1` times. Exhaustion raises `StructuredOutputError`.

## 5. Print JSON

```28:28:src/telecom_ai/cli.py
    rprint(result.model_dump_json(indent=2))
```

Rich prints indented JSON. A successful smoke run includes `customer.full_name`, the Baker Street address, `ftth_residential` (or whichever type the model chose), and bandwidth fields.

## Files touched, in order

| Step | File | Symbol |
|---|---|---|
| Entry | `src/telecom_ai/cli.py` | `app`, `main` |
| Prompt | `src/telecom_ai/prompts/order_intake.py` | `SYSTEM_PROMPT`, `build_user_prompt` |
| Coercion | `src/telecom_ai/llm/structured.py` | `coerce_to_model` |
| HTTP | `src/telecom_ai/llm/ollama_client.py` | `OllamaClient.generate_json` |
| Config | `src/telecom_ai/config.py` | `settings` |
| Schema | `src/telecom_ai/schemas/service_order.py` and siblings | `ServiceOrder` |
| Output | `src/telecom_ai/cli.py` | `model_dump_json` |

## Related chapters

- Prompts: [../03-advanced/03-prompts-and-few-shot.md](../03-advanced/03-prompts-and-few-shot.md)
- Structured outputs: [../03-advanced/02-structured-outputs.md](../03-advanced/02-structured-outputs.md)
- Pydantic: [../02-intermediate/03-pydantic-models.md](../02-intermediate/03-pydantic-models.md)
- httpx: [../02-intermediate/11-httpx.md](../02-intermediate/11-httpx.md)

## Try this

Without calling Ollama, run `pytest tests/test_ollama_client.py tests/test_schemas.py -q`. Which tests cover the retry path that `nl-order` relies on?

Hints: [../exercises.md](../exercises.md#04-walkthroughs01-nl-order).

## Further reading

- [Typer: one-file CLI](https://typer.tiangolo.com/tutorial/)
- Architecture: [../../architecture-m1.md](../../architecture-m1.md)
- Next: [kb-ingest](02-kb-ingest.md)
