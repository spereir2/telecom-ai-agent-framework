from __future__ import annotations

import pickle
from pathlib import Path

import pytest

from telecom_ai.rag.bm25_index import BM25Index, tokenize
from telecom_ai.rag.chunker import Chunk


def _fixture_chunks() -> list[Chunk]:
    return [
        Chunk(
            id="tmf/tmf641.md#0",
            text="TMF641 ServiceOrder requires serviceOrderItem and relatedParty fields.",
            source="tmf/tmf641.md",
            headings=["TMF641 Service Ordering", "Resource: ServiceOrder"],
            index=0,
        ),
        Chunk(
            id="tmf/tmf640.md#0",
            text="TMF640 Service Activation manages ONT provisioning and Monitor resources.",
            source="tmf/tmf640.md",
            headings=["TMF640 Service Activation", "Monitor Pattern"],
            index=0,
        ),
        Chunk(
            id="sops/business.md#0",
            text="SOP-PROV-002 covers business FTTH with mandatory static IPv4 allocation.",
            source="sops/business.md",
            headings=["SOP-PROV-002", "Business FTTH"],
            index=0,
        ),
        Chunk(
            id="sops/address.md#0",
            text="SOP-PROV-003 validates customer premises via UPRN lookup and footprint checks.",
            source="sops/address.md",
            headings=["SOP-PROV-003", "Address Validation"],
            index=0,
        ),
        Chunk(
            id="catalog/broadband.md#0",
            text="Residential tier R3 offers 500Mbps GPON broadband with dynamic IP.",
            source="catalog/broadband.md",
            headings=["NexFibre Product Catalog", "Residential Tiers"],
            index=0,
        ),
    ]


def test_tokenize_lowercases_and_splits_punctuation() -> None:
    assert tokenize("TMF641: SOP-PROV-002 (500Mbps XGS-PON)!") == [
        "tmf641",
        "sop",
        "prov",
        "002",
        "500mbps",
        "xgs",
        "pon",
    ]
    assert tokenize("   --- ... ???   ") == []


def test_bm25_exact_telecom_term_ranking() -> None:
    index = BM25Index.build(_fixture_chunks())

    assert index.count() == 5

    uprn_hits = index.query("UPRN footprint lookup", k=3)
    assert uprn_hits[0][0] == "sops/address.md#0"

    biz_hits = index.query("SOP-PROV-002 static IPv4", k=3)
    assert biz_hits[0][0] == "sops/business.md#0"

    tmf_hits = index.query("TMF641 serviceOrderItem", k=3)
    assert tmf_hits[0][0] == "tmf/tmf641.md#0"

    # Scores are strictly positive and sorted descending.
    scores = [score for _, score in biz_hits]
    assert all(score > 0.0 for score in scores)
    assert scores == sorted(scores, reverse=True)


def test_bm25_indexes_headings_for_continuation_chunks() -> None:
    chunks = [
        Chunk(
            id="doc.md#0",
            text="General overview of activation milestones.",
            source="doc.md",
            headings=["Overview"],
            index=0,
        ),
        Chunk(
            id="doc.md#1",
            text="Must be populated with a valid 12-digit identifier before submission.",
            source="doc.md",
            headings=["SOP-PROV-003", "UPRN Validation Rules"],
            index=1,
        ),
        Chunk(
            id="doc.md#2",
            text="Billing cycle starts once service state reaches active.",
            source="doc.md",
            headings=["Billing"],
            index=2,
        ),
    ]
    index = BM25Index.build(chunks)

    hits = index.query("UPRN validation", k=3)
    assert hits
    assert hits[0][0] == "doc.md#1"


def test_bm25_filters_zero_score_non_matches_and_respects_k() -> None:
    index = BM25Index.build(_fixture_chunks())

    assert index.query("nonexistent_xyzzy_token", k=5) == []

    # Only one chunk mentions "500Mbps" -> zero-score chunks must not be returned.
    hits = index.query("500Mbps", k=5)
    assert [cid for cid, _ in hits] == ["catalog/broadband.md#0"]

    # k=1 caps even when multiple chunks match ("SOP-PROV" appears in 2 chunks).
    capped = index.query("SOP-PROV", k=1)
    assert len(capped) == 1


def test_bm25_empty_index_empty_query_and_invalid_k() -> None:
    assert BM25Index().count() == 0
    assert BM25Index().query("TMF641") == []

    empty = BM25Index.build([])
    assert empty.count() == 0
    assert empty.query("TMF641") == []

    index = BM25Index.build(_fixture_chunks())
    assert index.query("   ???   ") == []

    with pytest.raises(ValueError, match="k must be positive"):
        index.query("TMF641", k=0)


def test_bm25_save_and_load_roundtrip(tmp_path: Path) -> None:
    index = BM25Index.build(_fixture_chunks())
    index_path = tmp_path / "nested" / "bm25_index.pkl"

    index.save(index_path)
    loaded = BM25Index.load(index_path)

    assert loaded.count() == index.count()
    assert loaded.query("TMF641 serviceOrderItem", k=3) == index.query(
        "TMF641 serviceOrderItem", k=3
    )
    assert loaded.query("SOP-PROV-002 static IPv4", k=3) == index.query(
        "SOP-PROV-002 static IPv4", k=3
    )


def test_bm25_load_errors(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        BM25Index.load(tmp_path / "missing.pkl")

    corrupt = tmp_path / "corrupt.pkl"
    with corrupt.open("wb") as fh:
        pickle.dump({"unexpected": True}, fh)

    with pytest.raises(ValueError, match="Invalid BM25 index"):
        BM25Index.load(corrupt)
