from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from telecom_ai.rag.bm25_index import BM25Index
from telecom_ai.rag.chunker import Chunk
from telecom_ai.rag.embeddings import Embedder
from telecom_ai.rag.retriever import (
    HybridRetriever,
    RetrievedChunk,
    RetrieverMode,
    reciprocal_rank_fusion,
)
from telecom_ai.rag.store import Store


class _StubEmbedder(Embedder):
    """Deterministic offline embedder mapping text -> fixed vectors."""

    def __init__(self, vectors: dict[str, list[float]]) -> None:
        super().__init__(model_name="stub")
        self._vectors = vectors
        self.calls: list[list[str]] = []

    def encode(self, texts: Sequence[str], batch_size: int = 64) -> list[list[float]]:
        batch = list(texts)
        self.calls.append(batch)
        return [self._vectors[text] for text in batch]


def _mini_corpus() -> tuple[list[Chunk], dict[str, list[float]]]:
    chunks = [
        Chunk(
            id="tmf/tmf641.md#0",
            text="TMF641 ServiceOrder defines serviceOrderItem and relatedParty.",
            source="tmf/tmf641.md",
            headings=["TMF641", "ServiceOrder"],
            index=0,
        ),
        Chunk(
            id="tmf/tmf640.md#0",
            text="TMF640 Service Activation handles ONT activation and Monitor polling.",
            source="tmf/tmf640.md",
            headings=["TMF640", "Activation"],
            index=0,
        ),
        Chunk(
            id="sops/business.md#0",
            text="SOP-PROV-002 business FTTH requires static IPv4 and business VLAN.",
            source="sops/business.md",
            headings=["SOP-PROV-002", "Business FTTH"],
            index=0,
        ),
        Chunk(
            id="sops/address.md#0",
            text="SOP-PROV-003 validates premises via UPRN lookup before ordering.",
            source="sops/address.md",
            headings=["SOP-PROV-003", "Address Validation"],
            index=0,
        ),
        Chunk(
            id="catalog/broadband.md#0",
            text="Residential tier R3 provides 500Mbps GPON FTTH broadband.",
            source="catalog/broadband.md",
            headings=["Product Catalog", "Residential"],
            index=0,
        ),
    ]
    # Orthogonal 5-D unit basis vectors, one per document.
    vectors = {
        chunks[0].text: [1.0, 0.0, 0.0, 0.0, 0.0],
        chunks[1].text: [0.0, 1.0, 0.0, 0.0, 0.0],
        chunks[2].text: [0.0, 0.0, 1.0, 0.0, 0.0],
        chunks[3].text: [0.0, 0.0, 0.0, 1.0, 0.0],
        chunks[4].text: [0.0, 0.0, 0.0, 0.0, 1.0],
    }
    return chunks, vectors


def _build_retriever(
    tmp_path: Path,
    extra_query_vectors: dict[str, list[float]] | None = None,
) -> tuple[HybridRetriever, _StubEmbedder]:
    chunks, vectors = _mini_corpus()
    if extra_query_vectors:
        vectors.update(extra_query_vectors)

    embedder = _StubEmbedder(vectors)
    store = Store(persist_path=tmp_path / "chroma")
    store.add(chunks, embedder.encode([c.text for c in chunks]))
    embedder.calls.clear()

    bm25 = BM25Index.build(chunks)
    return HybridRetriever(store=store, bm25=bm25, embedder=embedder), embedder


# --- RRF math tests ---


def test_rrf_exact_scores_and_consensus_boost() -> None:
    ranking_a = ["doc_a", "doc_b", "doc_c"]
    ranking_b = ["doc_b", "doc_d", "doc_a"]

    fused = reciprocal_rank_fusion([ranking_a, ranking_b], rrf_k=60)
    score_map = dict(fused)

    assert [doc_id for doc_id, _ in fused] == ["doc_b", "doc_a", "doc_d", "doc_c"]
    assert score_map["doc_b"] == pytest.approx(1.0 / 62 + 1.0 / 61)
    assert score_map["doc_a"] == pytest.approx(1.0 / 61 + 1.0 / 63)
    assert score_map["doc_d"] == pytest.approx(1.0 / 62)
    assert score_map["doc_c"] == pytest.approx(1.0 / 63)


def test_rrf_deduplicates_within_single_ranking_and_validates_k() -> None:
    fused = reciprocal_rank_fusion([["dup", "dup", "other"]], rrf_k=10)
    assert [doc_id for doc_id, _ in fused] == ["dup", "other"]
    assert fused[0][1] == pytest.approx(1.0 / 11)
    assert fused[1][1] == pytest.approx(1.0 / 12)
    assert reciprocal_rank_fusion([]) == []

    with pytest.raises(ValueError, match="rrf_k"):
        reciprocal_rank_fusion([["a"]], rrf_k=0)


# --- HybridRetriever tests ---


def test_retrieve_bm25_mode_skips_embedder_and_hydrates_chunk(tmp_path: Path) -> None:
    retriever, embedder = _build_retriever(tmp_path)

    results = retriever.retrieve("SOP-PROV-002 static IPv4", k=2, mode=RetrieverMode.bm25)

    assert embedder.calls == []
    assert len(results) >= 1
    top = results[0]
    assert isinstance(top, RetrievedChunk)
    assert top.id == "sops/business.md#0"
    assert top.source == "sops/business.md"
    assert top.headings == ["SOP-PROV-002", "Business FTTH"]
    assert "static IPv4" in top.text
    assert top.score > 0.0


def test_retrieve_dense_mode_handles_semantic_query_without_lexical_overlap(
    tmp_path: Path,
) -> None:
    query = "enterprise fiber dedicated endpoint"
    retriever, embedder = _build_retriever(
        tmp_path,
        # Closest to sops/business.md#0 ([0,0,1,0,0]), with zero exact keyword overlap.
        extra_query_vectors={query: [0.0, 0.0, 0.99, 0.1, 0.0]},
    )

    assert retriever.retrieve(query, k=3, mode="bm25") == []

    dense_results = retriever.retrieve(query, k=2, mode="dense")
    assert len(embedder.calls) == 1
    assert dense_results[0].id == "sops/business.md#0"
    # Cosine similarity (1 - distance) is higher-is-better and close to 1.0.
    assert dense_results[0].score > 0.9
    assert dense_results[0].score > dense_results[1].score


def test_retrieve_hybrid_rrf_boosts_consensus_chunk(tmp_path: Path) -> None:
    # Query matches "FTTH" in both sops/business.md#0 and catalog/broadband.md#0,
    # plus "static IPv4" uniquely in sops/business.md#0 -> BM25 puts business #1, broadband #2.
    # Dense vector puts broadband #1, tmf641 #2, business #3.
    #   BM25:  [sops/business.md#0 (#1), catalog/broadband.md#0 (#2)]
    #   Dense: [catalog/broadband.md#0 (#1), tmf/tmf641.md#0 (#2), sops/business.md#0 (#3)]
    # In RRF(k=60):
    #   catalog/broadband.md#0 = 1/62 + 1/61  (wins!)
    #   sops/business.md#0     = 1/61 + 1/63
    query = "static IPv4 FTTH"
    retriever, _ = _build_retriever(
        tmp_path,
        extra_query_vectors={query: [0.4, 0.0, 0.2, 0.0, 0.89]},
    )

    bm25_ids = [r.id for r in retriever.retrieve(query, k=5, mode=RetrieverMode.bm25)]
    dense_ids = [r.id for r in retriever.retrieve(query, k=5, mode=RetrieverMode.dense)]
    hybrid = retriever.retrieve(query, k=3, mode=RetrieverMode.hybrid)

    assert bm25_ids[:2] == ["sops/business.md#0", "catalog/broadband.md#0"]
    assert dense_ids[:3] == ["catalog/broadband.md#0", "tmf/tmf641.md#0", "sops/business.md#0"]
    assert [r.id for r in hybrid[:2]] == ["catalog/broadband.md#0", "sops/business.md#0"]
    assert hybrid[0].score == pytest.approx(1.0 / 62 + 1.0 / 61)
    assert hybrid[1].score == pytest.approx(1.0 / 61 + 1.0 / 63)


def test_from_disk_loads_persisted_indices(tmp_path: Path) -> None:
    chunks, vectors = _mini_corpus()
    chroma_dir = tmp_path / "chroma"
    store = Store(persist_path=chroma_dir)
    store.add(chunks, [vectors[c.text] for c in chunks])
    BM25Index.build(chunks).save(chroma_dir / "bm25_index.pkl")

    # Default bm25_path resolves to chroma_dir / "bm25_index.pkl"; BM25 mode never loads MiniLM.
    loaded = HybridRetriever.from_disk(chroma_dir)
    hits = loaded.retrieve("UPRN lookup", k=2, mode=RetrieverMode.bm25)

    assert len(hits) == 1
    assert hits[0].id == "sops/address.md#0"


def test_retriever_validation_and_empty_query(tmp_path: Path) -> None:
    retriever, _ = _build_retriever(tmp_path)

    assert retriever.retrieve("   ", k=5) == []

    with pytest.raises(ValueError, match="k must be positive"):
        retriever.retrieve("TMF641", k=0)

    with pytest.raises(ValueError):
        retriever.retrieve("TMF641", mode="invalid")

    with pytest.raises(ValueError, match="rrf_k"):
        HybridRetriever(
            store=Store(persist_path=tmp_path / "c2"),
            bm25=BM25Index(),
            embedder=Embedder(),
            rrf_k=0,
        )
