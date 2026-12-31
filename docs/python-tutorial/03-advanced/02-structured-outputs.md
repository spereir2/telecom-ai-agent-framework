# Structured outputs

A local 7B model will happily write prose. Provisioning needs a **typed object**. Structured output is the pattern: ask for JSON, validate it, and if validation fails, ask again with the error attached. `coerce_to_model` is the shared implementation for order intake, cited Q&A, and the LLM judge.

## Ask Ollama for JSON

```47:56:src/telecom_ai/llm/ollama_client.py
        payload: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "format": schema if schema is not None else "json",
            "options": {"num_ctx": self.num_ctx},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
```

Ollama's `format` field accepts `"json"` or a JSON Schema. `coerce_to_model` always passes `model_cls.model_json_schema()`, so the decoder is steered toward the Pydantic shape. `num_ctx` is the context window (default 8192), large enough for few-shot examples or several retrieved chunks.

## The re-ask loop

```20:43:src/telecom_ai/llm/structured.py
    """Call Ollama with JSON-mode + schema, then validate against `model_cls`.

    On validation failure, re-asks the model with the validation error
    appended to the user prompt, up to `max_retries` times.
    """
    client = client or OllamaClient()
    retries = settings.max_retries if max_retries is None else max_retries
    schema = model_cls.model_json_schema()
    last_error: Exception | None = None
    current_user = user

    for _ in range(retries + 1):
        try:
            raw = await client.generate_json(system=system, user=current_user, schema=schema)
            data = json.loads(raw)
            return model_cls.model_validate(data)
        except (json.JSONDecodeError, ValidationError, OllamaError) as exc:
            last_error = exc
            current_user = (
                f"{user}\n\nYour previous response was invalid: {exc}\n"
                f"Return ONLY a JSON object matching the provided schema."
            )

    raise StructuredOutputError(f"Failed after {retries + 1} attempts: {last_error}")
```

Walk through one failure:

1. The model returns `not json`.
2. `json.loads` raises `JSONDecodeError`.
3. The user prompt is rewritten to include that error.
4. The next attempt sees both the original request and the complaint.

The same path handles Pydantic `ValidationError` (missing `customer.full_name`, illegal enum, and so on) and `OllamaError` (timeouts). After `retries + 1` failures, the function raises `StructuredOutputError`.

Default `max_retries` is 2, so there are three attempts. Tests pass `max_retries=1` to keep fixtures small:

```70:77:tests/test_ollama_client.py
async def test_coerce_to_model_retries_on_invalid_json(
    patched_client: Callable[[list[str]], OllamaClient],
) -> None:
    client = patched_client(["not json", json.dumps(_valid_order_payload())])
    order = await coerce_to_model(
        ServiceOrder, system="sys", user="usr", client=client, max_retries=1
    )
    assert order.customer.full_name == "Jane Doe"
```

## Why validate after JSON mode?

JSON mode guarantees **syntax**, not **schema**. The model can emit `{"hello": "world"}` which is valid JSON and an invalid `ServiceOrder`. `model_validate` is the second gate. Citation checking adds a third gate for Q&A; see [07-cited-qa.md](07-cited-qa.md).

## One helper, three schemas

| Caller | Model class | Purpose |
|---|---|---|
| `telecom_ai.cli.main` | `ServiceOrder` | M1 order intake |
| `generate_cited_answer` | dynamic `Answer` subclass | M2 cited answer |
| `evals.qa_runner.judge_answer` | `JudgeVerdict` | LLM-as-judge |

All three reuse retries, schema export, and error wrapping. That is the LLM client abstraction in this repository: a thin `OllamaClient` plus one coercion function. There is no separate "agent runtime".

## Try this

Read `test_coerce_to_model_exhausts_retries`. How many HTTP responses does the mock supply, and which exception should the test observe?

Hints: [../exercises.md](../exercises.md#03-advanced02-structured-outputs).

## Further reading

- [Pydantic: Validation](https://docs.pydantic.dev/latest/concepts/models/#validating-data)
- [Ollama API: Chat](https://github.com/ollama/ollama/blob/main/docs/api.md#generate-a-chat-completion)
- [JSON Schema specification](https://json-schema.org/specification)
- Next: [Prompts and few-shot examples](03-prompts-and-few-shot.md)
