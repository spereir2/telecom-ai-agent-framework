from typing import Any

import httpx

from telecom_ai.config import settings


class OllamaError(RuntimeError):
    pass


class OllamaClient:
    def __init__(
        self,
        host: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        num_ctx: int | None = None,
    ) -> None:
        self.host = (host or settings.ollama_host).rstrip("/")
        self.model = model or settings.ollama_model
        self.timeout = settings.request_timeout_seconds if timeout is None else timeout
        self.num_ctx = settings.ollama_num_ctx if num_ctx is None else num_ctx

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

    async def generate_json(
        self,
        system: str,
        user: str,
        schema: dict[str, Any] | None = None,
    ) -> str:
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
        if resp.status_code != 200:
            raise OllamaError(f"Ollama returned {resp.status_code}: {resp.text}")
        data = resp.json()
        content = data.get("message", {}).get("content")
        if not isinstance(content, str):
            raise OllamaError(f"Unexpected response shape: {data!r}")
        return content
