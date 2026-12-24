"""Hybrid retriever combining BM25 + dense embeddings via Reciprocal Rank Fusion."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path

from telecom_ai.rag.bm25_index import BM25Index
from telecom_ai.rag.embeddings import Embedder
from telecom_ai.rag.store import DEFAULT_CHROMA_PATH, Store


class RetrieverMode(StrEnum):
    bm25 = "bm25"
    dense = "dense"
    hybrid = "hybrid"


@dataclass
class RetrievedChunk:
    id: str
    text: str
    score: float
    source: str
    headings: list[str] = field(default_factory=list)


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]],
    *,
    rrf_k: int = 60,
) -> list[tuple[str, float]]:
    """Fuse multiple ranked lists of document IDs using Reciprocal Rank Fusion.

    Each document receives ``1 / (rrf_k + rank)`` (1-indexed) from every ranking
    in which it appears. Ties are broken deterministically by first-seen order.
    """
    if rrf_k <= 0:
        raise ValueError("rrf_k must be positive")

    scores: dict[str, float] = {}
    first_seen: dict[str, int] = {}
    counter = 0

    for ranking in rankings:
        seen_in_ranking: set[str] = set()
        rank = 0
        for doc_id in ranking:
            if doc_id in seen_in_ranking:
                continue
            seen_in_ranking.add(doc_id)
            rank += 1
            if doc_id not in first_seen:
                first_seen[doc_id] = counter
                counter += 1
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (rrf_k + rank)

    ordered = sorted(scores.items(), key=lambda item: (-item[1], first_seen[item[0]]))
    return ordered


class HybridRetriever:
    """Retrieve chunks using BM25, dense, or hybrid (RRF) mode."""

    def __init__(
        self,
        store: Store,
        bm25: BM25Index,
        embedder: Embedder,
        rrf_k: int = 60,
    ) -> None:
        if rrf_k <= 0:
            raise ValueError("rrf_k must be positive")
        self._store = store
        self._bm25 = bm25
        self._embedder = embedder
        self.rrf_k = rrf_k

    def retrieve(
        self,
        query: str,
        k: int = 5,
        mode: RetrieverMode | str = RetrieverMode.hybrid,
    ) -> list[RetrievedChunk]:
        """Return the top-k chunks ranked by the selected mode.

        Scores are always higher-is-better:
        - ``bm25``: raw BM25Okapi score
        - ``dense``: cosine similarity (``1.0 - cosine_distance``)
        - ``hybrid``: Reciprocal Rank Fusion score over BM25 + dense rankings
        """
        if k <= 0:
            raise ValueError("k must be positive")
        resolved_mode = RetrieverMode(mode)
        if not query.strip():
            return []

        scored_ids: list[tuple[str, float]]
        if resolved_mode is RetrieverMode.bm25:
            scored_ids = self._bm25.query(query, k=k)
        elif resolved_mode is RetrieverMode.dense:
            query_vec = self._embedder.encode_one(query)
            dense_hits = self._store.query_dense(query_vec, k=k)
            scored_ids = [(cid, 1.0 - dist) for cid, dist in dense_hits]
        else:
            candidate_k = max(k * 3, 20)
            bm25_ids = [cid for cid, _ in self._bm25.query(query, k=candidate_k)]
            query_vec = self._embedder.encode_one(query)
            dense_ids = [cid for cid, _ in self._store.query_dense(query_vec, k=candidate_k)]
            scored_ids = reciprocal_rank_fusion(
                [bm25_ids, dense_ids],
                rrf_k=self.rrf_k,
            )[:k]

        if not scored_ids:
            return []

        chunks_by_id = self._store.get_many([cid for cid, _ in scored_ids])
        results: list[RetrievedChunk] = []
        for cid, score in scored_ids:
            chunk = chunks_by_id.get(cid)
            if chunk is None:
                continue
            results.append(
                RetrievedChunk(
                    id=chunk.id,
                    text=chunk.text,
                    score=score,
                    source=chunk.source,
                    headings=list(chunk.headings),
                )
            )
        return results

    @classmethod
    def from_disk(
        cls,
        chroma_path: Path = DEFAULT_CHROMA_PATH,
        bm25_path: Path | None = None,
        model_name: str | None = None,
    ) -> HybridRetriever:
        """Convenience constructor that loads persisted indices from disk."""
        resolved_chroma = Path(chroma_path)
        resolved_bm25 = (
            Path(bm25_path) if bm25_path is not None else resolved_chroma / "bm25_index.pkl"
        )
        store = Store(persist_path=resolved_chroma)
        bm25 = BM25Index.load(resolved_bm25)
        embedder = Embedder(model_name) if model_name is not None else Embedder()
        return cls(store=store, bm25=bm25, embedder=embedder)
