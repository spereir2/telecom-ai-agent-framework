"""BM25 index over corpus chunks, serialised alongside ChromaDB."""

from __future__ import annotations

import pickle
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from rank_bm25 import BM25Okapi

from telecom_ai.rag.chunker import Chunk

DEFAULT_INDEX_PATH = Path(".chroma") / "bm25_index.pkl"
_TOKEN_RE = re.compile(r"[a-z0-9]+")
_FORMAT_VERSION = 1


def tokenize(text: str) -> list[str]:
    """Lowercase and split text on whitespace and punctuation into alphanumeric tokens."""
    return _TOKEN_RE.findall(text.lower())


class BM25Index:
    """Build, query, and persist a rank-bm25 (Okapi) index over ``Chunk`` objects."""

    def __init__(self, chunk_ids: Sequence[str] = (), bm25: Any = None) -> None:
        self._chunk_ids: list[str] = list(chunk_ids)
        self._bm25: Any = bm25

    @classmethod
    def build(cls, chunks: Sequence[Chunk]) -> BM25Index:
        """Construct an index from chunks using the module tokeniser.

        Heading metadata is indexed alongside each chunk's body text so
        continuation chunks remain discoverable by their enclosing section name.
        """
        if not chunks:
            return cls()

        tokenized_corpus = [tokenize(" ".join([*chunk.headings, chunk.text])) for chunk in chunks]
        bm25 = BM25Okapi(tokenized_corpus)
        return cls(chunk_ids=[chunk.id for chunk in chunks], bm25=bm25)

    def query(self, text: str, k: int = 5) -> list[tuple[str, float]]:
        """Return ``(chunk_id, score)`` pairs for the top-k positive BM25 matches."""
        if k <= 0:
            raise ValueError("k must be positive")
        if self._bm25 is None or not self._chunk_ids:
            return []

        tokens = tokenize(text)
        if not tokens:
            return []

        raw_scores = self._bm25.get_scores(tokens)
        scored: list[tuple[int, str, float]] = [
            (idx, chunk_id, float(score))
            for idx, (chunk_id, score) in enumerate(zip(self._chunk_ids, raw_scores, strict=True))
            if float(score) > 0.0
        ]
        scored.sort(key=lambda item: (-item[2], item[0]))
        return [(chunk_id, score) for _, chunk_id, score in scored[:k]]

    def count(self) -> int:
        """Return the number of indexed chunks."""
        return len(self._chunk_ids)

    def save(self, path: Path = DEFAULT_INDEX_PATH) -> None:
        """Persist the BM25 index to disk alongside ChromaDB."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": _FORMAT_VERSION,
            "chunk_ids": self._chunk_ids,
            "bm25": self._bm25,
        }
        with target.open("wb") as fh:
            pickle.dump(payload, fh, protocol=pickle.HIGHEST_PROTOCOL)

    @classmethod
    def load(cls, path: Path = DEFAULT_INDEX_PATH) -> BM25Index:
        """Load a previously saved BM25 index from disk."""
        source = Path(path)
        if not source.exists():
            raise FileNotFoundError(f"BM25 index not found at {source}")
        with source.open("rb") as fh:
            payload = pickle.load(fh)
        if not isinstance(payload, dict) or "chunk_ids" not in payload or "bm25" not in payload:
            raise ValueError(f"Invalid BM25 index file at {source}")
        return cls(chunk_ids=payload["chunk_ids"], bm25=payload["bm25"])
