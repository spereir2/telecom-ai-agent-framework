# pydantic-settings

Configuration is data that changes between machines: the Ollama host, model tag, context window, timeout. This project loads it with **pydantic-settings**, which reads environment variables and an optional `.env` file into a validated model.

## The `Settings` class

```1:14:src/telecom_ai/config.py
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="TELECOM_AI_", env_file=".env", extra="ignore")

    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    ollama_num_ctx: int = 8192
    request_timeout_seconds: float = 300.0
    max_retries: int = 2


settings = Settings()
```

Read this slowly:

1. `class Settings(BaseSettings)` — a Pydantic model that also looks at the environment.
2. `env_prefix="TELECOM_AI_"` — the field `ollama_host` is overridden by `TELECOM_AI_OLLAMA_HOST`.
3. `env_file=".env"` — values may also come from a local `.env` file (gitignored).
4. `extra="ignore"` — unknown environment keys do not crash startup.
5. Field defaults match the README: local Ollama, `qwen2.5:7b`, 8192 context tokens, 300 second timeout, 2 retries.
6. `settings = Settings()` constructs one process-wide instance at import time.

Pydantic coerces strings from the environment into `int` and `float`. `TELECOM_AI_OLLAMA_NUM_CTX=4096` becomes the integer `4096`.

## Who reads `settings`

The Ollama client uses it for defaults:

```20:23:src/telecom_ai/llm/ollama_client.py
        self.host = (host or settings.ollama_host).rstrip("/")
        self.model = model or settings.ollama_model
        self.timeout = settings.request_timeout_seconds if timeout is None else timeout
        self.num_ctx = settings.ollama_num_ctx if num_ctx is None else num_ctx
```

Constructor arguments win when provided; otherwise the process settings apply.

The retry loop reads the retry budget:

```26:26:src/telecom_ai/llm/structured.py
    retries = settings.max_retries if max_retries is None else max_retries
```

The QA eval defaults `--model` to the configured tag:

```310:310:evals/qa_runner.py
    parser.add_argument("--model", default=settings.ollama_model, help="Ollama model tag")
```

## Override without editing code

```bash
export TELECOM_AI_OLLAMA_HOST=http://192.168.1.10:11434
export TELECOM_AI_OLLAMA_MODEL=llama3.1:8b
python -c "from telecom_ai.config import settings; print(settings.ollama_host, settings.ollama_model)"
```

CLI flags such as `nl-order --model ...` still override the model for a single run by constructing `OllamaClient(model=model)`.

## Name clash with Chroma

ChromaDB also has a settings object. The store imports it under an alias:

```11:11:src/telecom_ai/rag/store.py
from chromadb.config import Settings as ChromaSettings
```

`Settings as ChromaSettings` avoids colliding with any future import of `telecom_ai.config.Settings`. The store then disables telemetry:

```29:32:src/telecom_ai/rag/store.py
        self._client: Any = chromadb.PersistentClient(
            path=str(self.persist_path),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
```

## Try this

Print `settings.model_dump()`. Then set `TELECOM_AI_MAX_RETRIES=0` and print it again in a new process. Which field changed?

Hints: [../exercises.md](../exercises.md#02-intermediate05-pydantic-settings).

## Further reading

- [pydantic-settings documentation](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
- [Pydantic models](https://docs.pydantic.dev/latest/concepts/models/)
- Project README configuration notes: [../../../README.md](../../../README.md)
- Next: [Typing](06-typing.md)
