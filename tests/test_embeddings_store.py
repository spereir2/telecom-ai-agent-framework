from __future__ import annotations

from pathlib import Path
from typing import Any, ClassVar

import pytest

from telecom_ai.rag.chunker import Chunk
from telecom_ai.rag.embeddings import DEFAULT_MODEL, Embedder
from telecom_ai.rag.store import Store


class _FakeSentenceTransformer:
    """Offline stand-in for SentenceTransformer that records calls."""

    init_calls: ClassVar[list[str]] = []

    def __init__(self, model_name: str) -> None:
        self.model_name = model_name
        self.encode_calls: list[dict[str, Any]] = []
        _FakeSentenceTransformer.init_calls.append(model_name)

    def encode(
        self,
        texts: list[str],
        *,
        batch_size: int = 32,
        show_progress_bar: bool = False,
        convert_to_numpy: bool = True,
        normalize_embeddings: bool = False,
    ) -> Any:
        self.encode_calls.append(
            {
                "texts": texts,
                "batch_size": batch_size,
                "show_progress_bar": show_progress_bar,
                "convert_to_numpy": convert_to_numpy,
                "normalize_embeddings": normalize_embeddings,
            }
        )
        rows = [[float(len(t)), float(i + 1), 0.5] for i, t in enumerate(texts)]
        return _FakeArray(rows)


class _FakeArray:
    """Minimal ndarray-like object implementing .tolist()."""

    def __init__(self, rows: list[list[float]]) -> None:
        self._rows = rows

    def tolist(self) -> list[list[float]]:
        return self._rows


def _sample_chunks() -> list[Chunk]:
    return [
        Chunk(
            id="tmf/tmf641.md#0",
            text="TMF641 ServiceOrder requires serviceOrderItem and relatedParty.",
            source="tmf/tmf641.md",
            headings=["TMF641", "ServiceOrder"],
            index=0,
        ),
        Chunk(
            id="sops/business.md#1",
            text="Business FTTH requires a static IPv4 allocation.",
            source="sops/business.md",
            headings=["SOP-PROV-002", "Static IP"],
            index=1,
        ),
        Chunk(
            id="flat.md#0",
            text="Plain note with no markdown headings.",
            source="flat.md",
            headings=[],
            index=0,
        ),
    ]


# --- Embedder tests ---


def test_embedder_empty_input_does_not_load_model(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeSentenceTransformer.init_calls.clear()
    monkeypatch.setattr("sentence_transformers.SentenceTransformer", _FakeSentenceTransformer)

    embedder = Embedder()
    assert embedder.encode([]) == []
    assert _FakeSentenceTransformer.init_calls == []


def test_embedder_batches_normalizes_and_caches_model(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeSentenceTransformer.init_calls.clear()
    monkeypatch.setattr("sentence_transformers.SentenceTransformer", _FakeSentenceTransformer)

    embedder = Embedder()
    vectors = embedder.encode(["alpha", "beta gamma"], batch_size=16)
    single = embedder.encode_one("delta")

    assert _FakeSentenceTransformer.init_calls == [DEFAULT_MODEL]
    assert vectors == [[5.0, 1.0, 0.5], [10.0, 2.0, 0.5]]
    assert all(isinstance(v, float) for row in vectors for v in row)
    assert single == [5.0, 1.0, 0.5]

    model = embedder._model
    assert isinstance(model, _FakeSentenceTransformer)
    assert model.encode_calls[0]["batch_size"] == 16
    assert model.encode_calls[0]["normalize_embeddings"] is True
    assert model.encode_calls[0]["show_progress_bar"] is False


def test_embedder_invalid_batch_size_raises() -> None:
    embedder = Embedder()
    with pytest.raises(ValueError, match="batch_size"):
        embedder.encode(["hello"], batch_size=0)


# --- Store tests ---


def test_store_add_and_get_roundtrip(tmp_path: Path) -> None:
    store = Store(persist_path=tmp_path / "chroma")
    chunks = _sample_chunks()
    embeddings = [
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
    ]

    store.add(chunks, embeddings)

    assert store.count() == 3
    for expected in chunks:
        actual = store.get(expected.id)
        assert actual == expected


def test_store_persists_across_reopen(tmp_path: Path) -> None:
    db_path = tmp_path / "chroma"
    chunks = _sample_chunks()[:2]
    embeddings = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]]

    first = Store(persist_path=db_path)
    first.add(chunks, embeddings)

    reopened = Store(persist_path=db_path)
    assert reopened.count() == 2
    assert reopened.get("tmf/tmf641.md#0") == chunks[0]
    hits = reopened.query_dense([0.95, 0.05, 0.0], k=1)
    assert hits[0][0] == "tmf/tmf641.md#0"


def test_store_query_dense_ranking_and_clamping(tmp_path: Path) -> None:
    store = Store(persist_path=tmp_path / "chroma")
    chunks = _sample_chunks()
    embeddings = [
        [1.0, 0.0, 0.0],
        [0.0, 1.0, 0.0],
        [0.0, 0.0, 1.0],
    ]
    store.add(chunks, embeddings)

    # Asking for more results than exist in the store should clamp safely.
    results = store.query_dense([0.1, 0.99, 0.0], k=10)
    assert len(results) == 3
    assert results[0][0] == "sops/business.md#1"
    assert results[0][1] < results[1][1]


def test_store_query_dense_empty_and_invalid_k(tmp_path: Path) -> None:
    store = Store(persist_path=tmp_path / "chroma")

    assert store.query_dense([1.0, 0.0, 0.0], k=5) == []
    with pytest.raises(ValueError, match="k must be positive"):
        store.query_dense([1.0, 0.0, 0.0], k=0)


def test_store_get_missing_and_get_many(tmp_path: Path) -> None:
    store = Store(persist_path=tmp_path / "chroma")
    chunks = _sample_chunks()
    store.add(chunks, [[1.0, 0.0], [0.0, 1.0], [0.7, 0.7]])

    assert store.get("does-not-exist#0") is None
    assert store.get_many([]) == {}

    found = store.get_many(["sops/business.md#1", "missing#0", "sops/business.md#1", "flat.md#0"])
    assert set(found.keys()) == {"sops/business.md#1", "flat.md#0"}
    assert found["flat.md#0"].headings == []


def test_store_upsert_and_reset(tmp_path: Path) -> None:
    store = Store(persist_path=tmp_path / "chroma")
    original = _sample_chunks()[0]
    store.add([original], [[1.0, 0.0]])

    updated = Chunk(
        id=original.id,
        text="Updated TMF641 text.",
        source=original.source,
        headings=["TMF641", "Updated"],
        index=0,
    )
    store.add([updated], [[0.0, 1.0]])

    assert store.count() == 1
    assert store.get(original.id) == updated

    store.reset()
    assert store.count() == 0
    assert store.get(original.id) is None


def test_store_add_edge_cases(tmp_path: Path) -> None:
    store = Store(persist_path=tmp_path / "chroma")
    # Empty add is a safe no-op.
    store.add([], [])
    assert store.count() == 0

    with pytest.raises(ValueError, match="same length"):
        store.add([_sample_chunks()[0]], [[1.0, 0.0], [0.0, 1.0]])
