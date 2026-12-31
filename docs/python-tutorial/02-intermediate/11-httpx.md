# httpx

**httpx** is the HTTP client. This project uses the async API to talk to a local Ollama server. There is no other HTTP service in M1/M2.

## GET for health

```25:39:src/telecom_ai/llm/ollama_client.py
    async def health(self) -> list[str]:
        """Return available model tags from Ollama, raising ``OllamaError`` if unreachable."""
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0, connect=5.0)) as client:
                resp = await client.get(f"{self.host}/api/tags")
        except httpx.HTTPError as exc:
            raise OllamaError(
                f"Could not reach Ollama at {self.host}: {exc}. "
                "Ensure Ollama is running (e.g. `make up` or `ollama serve`)."
            ) from exc
        if resp.status_code != 200:
            raise OllamaError(f"Ollama returned {resp.status_code}: {resp.text}")
        data = resp.json()
        models = data.get("models", [])
        return [str(m["name"]) for m in models if isinstance(m, dict) and "name" in m]
```

- `client.get(...)` sends HTTP GET.
- `await` waits for the response without blocking the event loop ([03-advanced/01-async-await.md](../03-advanced/01-async-await.md)).
- `resp.json()` parses the body as JSON.
- Non-200 status codes become `OllamaError`.
- `httpx.HTTPError` is the base class for connection and timeout failures.

`health()` is available on the client. The Makefile `doctor` target uses `curl` against the same `/api/tags` endpoint rather than calling this method.

## POST JSON for chat

```47:61:src/telecom_ai/llm/ollama_client.py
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
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(connect=10.0, read=self.timeout, write=30.0, pool=5.0)
            ) as client:
                resp = await client.post(f"{self.host}/api/chat", json=payload)
```

`json=payload` serialises the dict and sets `Content-Type: application/json`. `stream: False` asks for one complete response rather than a token stream. `format` is either `"json"` or a JSON Schema object, which is Ollama's structured-output switch.

The client then reads the assistant message:

```74:78:src/telecom_ai/llm/ollama_client.py
        data = resp.json()
        content = data.get("message", {}).get("content")
        if not isinstance(content, str):
            raise OllamaError(f"Unexpected response shape: {data!r}")
        return content
```

`.get("message", {})` avoids a `KeyError` if the shape is wrong; the `isinstance` check still fails closed.

## Timeouts

`httpx.Timeout(10.0, connect=5.0)` sets a default of 10 seconds and a 5 second connect timeout for health checks. Generation uses separate connect, read, write, and pool limits. Read timeout defaults to `settings.request_timeout_seconds` (300), because a 7B model on CPU can be slow.

Timeouts and connect errors are wrapped:

```62:71:src/telecom_ai/llm/ollama_client.py
        except httpx.TimeoutException as exc:
            raise OllamaError(
                f"Ollama request to {self.host} timed out after {self.timeout:.0f}s "
                f"(model={self.model}, num_ctx={self.num_ctx})."
            ) from exc
        except httpx.HTTPError as exc:
            raise OllamaError(
                f"Could not reach Ollama at {self.host}: {exc}. "
                "Ensure Ollama is running (e.g. `make up` or `ollama serve`)."
            ) from exc
```

`TimeoutException` is a subclass of `HTTPError`, so it is caught first.

## Testing with `MockTransport`

Unit tests never need a live Ollama. They replace the client's transport:

```29:36:tests/test_ollama_client.py
def _mock_transport(responses: list[str]) -> httpx.MockTransport:
    iterator = iter(responses)

    def handler(request: httpx.Request) -> httpx.Response:
        content = next(iterator)
        return httpx.Response(200, json={"message": {"content": content}})

    return httpx.MockTransport(handler)
```

`MockTransport` calls `handler` instead of opening a socket. The fixture patches `httpx.AsyncClient.__init__` so every client created by `OllamaClient` receives that transport. See [13-pytest.md](13-pytest.md).

A test can also assert on the request:

```110:112:tests/test_ollama_client.py
    def handler(request: httpx.Request) -> httpx.Response:
        captured.append((str(request.url), json.loads(request.content.decode("utf-8"))))
        return httpx.Response(200, json={"message": {"content": '{"ok": true}'}})
```

That is how the suite checks that a trailing slash on the host is stripped and that `num_ctx` is forwarded.

## Try this

Read `test_generate_json_sends_num_ctx_and_strips_host_slash`. What URL and `options` dict does it expect?

Hints: [../exercises.md](../exercises.md#02-intermediate11-httpx).

## Further reading

- [httpx documentation](https://www.python-httpx.org/)
- [httpx async client](https://www.python-httpx.org/async/)
- [httpx timeouts](https://www.python-httpx.org/advanced/timeouts/)
- [Ollama API: Generate a chat completion](https://github.com/ollama/ollama/blob/main/docs/api.md#generate-a-chat-completion)
- Next: [Typer and Rich](12-typer-and-rich.md)
