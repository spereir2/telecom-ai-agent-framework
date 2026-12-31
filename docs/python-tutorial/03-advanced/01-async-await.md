# async / await

Ollama calls spend most of their time waiting on HTTP. Python's **asyncio** lets a function pause at `await` without blocking a thread. This project uses asyncio for every LLM call. Retrieval, chunking, and indexing stay synchronous.

## Coroutines

```25:26:src/telecom_ai/llm/ollama_client.py
    async def health(self) -> list[str]:
        """Return available model tags from Ollama, raising ``OllamaError`` if unreachable."""
```

`async def` defines a **coroutine function**. Calling `client.health()` does not run the body immediately; it returns a coroutine object. You must `await` it (or schedule it) to execute.

Inside the coroutine, `await` yields until the HTTP response arrives:

```29:29:src/telecom_ai/llm/ollama_client.py
                resp = await client.get(f"{self.host}/api/tags")
```

While this coroutine waits, the event loop could run other tasks. The CLIs here do not start concurrent tasks; they still use async because httpx's async client is the natural fit, and because `coerce_to_model` is async all the way down.

## Bridging sync CLI code to async

Typer commands are ordinary `def` functions. They cannot `await` directly. The pattern is a nested coroutine plus `asyncio.run`:

```17:27:src/telecom_ai/cli.py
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

`asyncio.run(_run())` creates an event loop, runs the coroutine to completion, closes the loop, and returns the `ServiceOrder`. `kb-ask` uses the same bridge around `answer_with_citations`.

Eval entry points do likewise:

```130:130:evals/runner.py
    summary = asyncio.run(run(args.model))
```

## Async all the way down

```13:13:src/telecom_ai/llm/structured.py
async def coerce_to_model[T: BaseModel](
```

```32:33:src/telecom_ai/llm/structured.py
        try:
            raw = await client.generate_json(system=system, user=current_user, schema=schema)
```

Because `generate_json` is async, every caller that waits on it must also be async: `generate_cited_answer`, `answer_with_citations`, `judge_answer`, and the eval `_run_case` helpers.

A sync function may **call** an async function only by obtaining a coroutine and running it. It cannot `await`.

## Sequential awaits, not concurrency

The M1 eval loops over cases one at a time:

```89:89:evals/runner.py
    results = [await _run_case(client, c) for c in cases]
```

This is a list comprehension of **already completed** results: each `_run_case` is awaited before the next starts. There is no `asyncio.gather`. Latency numbers therefore include one model call after another, which matches how a single local GPU typically serves one request at a time.

The QA eval is the same shape: retrieve (sync), then `await generate_cited_answer`, then optionally `await judge_answer`.

## Async tests

```56:58:tests/test_ollama_client.py
async def test_generate_json_success(patched_client: Callable[[list[str]], OllamaClient]) -> None:
    client = patched_client([json.dumps(_valid_order_payload())])
    raw = await client.generate_json(system="sys", user="usr")
```

pytest-asyncio runs the test coroutine. See [02-intermediate/13-pytest.md](../02-intermediate/13-pytest.md).

## What is not async

- `chunk_document`, `Embedder.encode`, `Store.query_dense`, `BM25Index.query`, and `HybridRetriever.retrieve` are synchronous. They are CPU- or disk-bound and finish quickly compared with a 7B generation.
- `ingest_corpus` is synchronous. Embedding the corpus can take a while, but it does not talk to Ollama.

Mixing styles is normal: `kb-ask` loads the retriever synchronously, then `asyncio.run`s the QA coroutine.

## Try this

Find every `asyncio.run` call in the repository. For each, name the coroutine it starts and the CLI or module entry point that owns it.

Hints: [../exercises.md](../exercises.md#03-advanced01-async-await).

## Further reading

- [Library reference: `asyncio`](https://docs.python.org/3/library/asyncio.html)
- [Library reference: Coroutines and tasks](https://docs.python.org/3/library/asyncio-task.html)
- [Library reference: Runners](https://docs.python.org/3/library/asyncio-runner.html)
- [PEP 492: Coroutines with async and await syntax](https://peps.python.org/pep-0492/)
- Next: [Structured outputs](02-structured-outputs.md)
