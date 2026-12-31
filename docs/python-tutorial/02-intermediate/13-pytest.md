# pytest

**pytest** is the test runner. The suite lives in `tests/` and is configured in `pyproject.toml`. Continuous integration runs `pytest` after Ruff and mypy.

## Configuration

```73:76:pyproject.toml
[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
addopts = "-ra --strict-markers"
```

- `testpaths = ["tests"]` — collect tests from that folder.
- `asyncio_mode = "auto"` — `async def test_...` functions run on an event loop (pytest-asyncio).
- `-ra` — show extra summary info for non-passing tests.
- `--strict-markers` — unknown markers are errors.

Run the suite with `make test` or `pytest`. A single file: `pytest tests/test_chunker.py`.

## Anatomy of a test

```31:36:tests/test_schemas.py
def test_service_order_minimal_valid() -> None:
    order = ServiceOrder(**_valid_order_kwargs())
    assert order.state is OrderState.DRAFT
    assert order.order_id.startswith("ord_")
    assert order.service_address.country_code == "GB"
    assert order.customer.customer_type is CustomerType.RESIDENTIAL
```

- The function name starts with `test_`.
- `assert` checks a condition. A failed assert fails the test.
- Helpers such as `_valid_order_kwargs` keep fixtures out of the way.

## Expecting exceptions

```112:116:tests/test_chunker.py
def test_invalid_token_budgets_raise(tmp_path: Path) -> None:
    path = _write(tmp_path, "doc.md", "content")

    with pytest.raises(ValueError):
        chunk_document(path, tmp_path, max_tokens=0)
```

`match=` can assert on the message:

```175:176:tests/test_embeddings_store.py
    with pytest.raises(ValueError, match="k must be positive"):
        store.query_dense([1.0, 0.0, 0.0], k=0)
```

## `tmp_path`

pytest injects a unique temporary directory when a test asks for `tmp_path: Path`. Chunker tests write markdown there; store tests persist Chroma under `tmp_path / "chroma"`. Nothing touches the developer's real `.chroma/`.

## Fixtures and `monkeypatch`

```39:53:tests/test_ollama_client.py
@pytest.fixture
def patched_client(monkeypatch: pytest.MonkeyPatch) -> Callable[[list[str]], OllamaClient]:
    def install(responses: list[str]) -> OllamaClient:
        transport = _mock_transport(responses)

        original_init = httpx.AsyncClient.__init__

        def patched_init(self, *args, **kwargs):  # type: ignore[no-untyped-def]
            kwargs["transport"] = transport
            original_init(self, *args, **kwargs)

        monkeypatch.setattr(httpx.AsyncClient, "__init__", patched_init)
        return OllamaClient(host="http://test", model="test-model")

    return install
```

- `@pytest.fixture` registers the helper.
- `monkeypatch.setattr` replaces an attribute for the duration of the test, then restores it.
- The fixture returns `install`, so each test chooses its canned responses.

`monkeypatch.setattr("sentence_transformers.SentenceTransformer", _FakeSentenceTransformer)` keeps embedding tests offline. `monkeypatch.setattr("telecom_ai.rag.cli.Embedder", _HashEmbedder)` swaps the class used by the ingest CLI.

## Async tests

```56:59:tests/test_ollama_client.py
async def test_generate_json_success(patched_client: Callable[[list[str]], OllamaClient]) -> None:
    client = patched_client([json.dumps(_valid_order_payload())])
    raw = await client.generate_json(system="sys", user="usr")
    assert json.loads(raw)["customer"]["full_name"] == "Jane Doe"
```

Because `asyncio_mode = "auto"`, you write `async def` and `await` directly. No `@pytest.mark.asyncio` is required.

## Approximate floats

```111:111:tests/test_retriever.py
    assert score_map["doc_b"] == pytest.approx(1.0 / 62 + 1.0 / 61)
```

`pytest.approx` compares floating-point RRF scores without demanding exact binary equality.

## What the suite covers

| File | Focus |
|---|---|
| `test_schemas.py` | Pydantic constraints and JSON round-trip |
| `test_ollama_client.py` | HTTP client, retries, timeouts (mocked) |
| `test_chunker.py` | Heading stack, overlap, edge cases |
| `test_embeddings_store.py` | Lazy embedder, Chroma persistence |
| `test_bm25_index.py` | Tokeniser, ranking, pickle round-trip |
| `test_retriever.py` | RRF math and hybrid modes |
| `test_qa_prompt.py` | Prompt shape, citation validation, retries |
| `test_rag_cli.py` | Typer ingest / ask / show |
| `test_qa_dataset.py` | Eval JSONL aligns with live chunk ids |
| `test_qa_runner.py` | Hit-rate, keyword overlap, judge aggregation |

The default CI job does **not** call a live LLM. Tests that need model output mock httpx.

## Try this

Run `pytest tests/test_chunker.py -q`. Then read `test_heading_hierarchy_tracked` and explain why `"Content B here"` must not still list `Sub A1`.

Hints: [../exercises.md](../exercises.md#02-intermediate13-pytest).

## Further reading

- [pytest documentation](https://docs.pytest.org/en/stable/)
- [pytest: How to use fixtures](https://docs.pytest.org/en/stable/how-to/fixtures.html)
- [pytest: monkeypatch](https://docs.pytest.org/en/stable/how-to/monkeypatch.html)
- [pytest: tmp_path](https://docs.pytest.org/en/stable/how-to/tmp_path.html)
- [pytest-asyncio](https://pytest-asyncio.readthedocs.io/en/stable/)
- Next folder: [03-advanced](../03-advanced/README.md)
