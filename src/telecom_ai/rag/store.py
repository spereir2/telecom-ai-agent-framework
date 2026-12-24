"""ChromaDB persistent collection wrapper."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings as ChromaSettings

from telecom_ai.rag.chunker import Chunk

DEFAULT_CHROMA_PATH = Path(".chroma")
COLLECTION_NAME = "telecom_kb"


class Store:
    """Manages a persistent ChromaDB collection for telecom knowledge base chunks."""

    def __init__(
        self,
        persist_path: Path = DEFAULT_CHROMA_PATH,
        collection_name: str = COLLECTION_NAME,
    ) -> None:
        self.persist_path = Path(persist_path)
        self.collection_name = collection_name
        self._client: Any = chromadb.PersistentClient(
            path=str(self.persist_path),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection: Any = self._get_or_create_collection()

    def _get_or_create_collection(self) -> Any:
        return self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def add(self, chunks: Sequence[Chunk], embeddings: Sequence[Sequence[float]]) -> None:
        """Upsert chunks with their pre-computed embeddings."""
        if len(chunks) != len(embeddings):
            raise ValueError(
                f"chunks and embeddings must have the same length ({len(chunks)} != {len(embeddings)})"
            )
        if not chunks:
            return

        self._collection.upsert(
            ids=[chunk.id for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            embeddings=[list(vec) for vec in embeddings],
            metadatas=[
                {
                    "source": chunk.source,
                    "headings": json.dumps(chunk.headings),
                    "index": chunk.index,
                }
                for chunk in chunks
            ],
        )

    def query_dense(self, embedding: Sequence[float], k: int = 5) -> list[tuple[str, float]]:
        """Return (chunk_id, distance) pairs for the k nearest neighbours."""
        if k <= 0:
            raise ValueError("k must be positive")
        total = self.count()
        if total == 0:
            return []

        result = self._collection.query(
            query_embeddings=[list(embedding)],
            n_results=min(k, total),
            include=["distances"],
        )
        ids: list[str] = (result.get("ids") or [[]])[0]
        distances: list[float] = (result.get("distances") or [[]])[0]
        return [(str(cid), float(dist)) for cid, dist in zip(ids, distances, strict=True)]

    def get(self, chunk_id: str) -> Chunk | None:
        """Retrieve a single chunk by its deterministic id."""
        return self.get_many([chunk_id]).get(chunk_id)

    def get_many(self, chunk_ids: Sequence[str]) -> dict[str, Chunk]:
        """Retrieve multiple chunks by id in one ChromaDB call."""
        if not chunk_ids:
            return {}
        unique_ids = list(dict.fromkeys(chunk_ids))
        result = self._collection.get(
            ids=unique_ids,
            include=["documents", "metadatas"],
        )
        ids: list[str] = result.get("ids") or []
        documents: list[str] = result.get("documents") or []
        metadatas: list[Mapping[str, Any]] = result.get("metadatas") or []

        chunks: dict[str, Chunk] = {}
        for cid, doc, meta in zip(ids, documents, metadatas, strict=True):
            chunks[str(cid)] = _chunk_from_record(str(cid), str(doc), meta)
        return chunks

    def count(self) -> int:
        """Return the number of chunks currently stored in the collection."""
        return int(self._collection.count())

    def reset(self) -> None:
        """Drop and recreate the collection so re-ingestion leaves no stale chunks."""
        self._client.delete_collection(name=self.collection_name)
        self._collection = self._get_or_create_collection()


def _chunk_from_record(chunk_id: str, document: str, metadata: Mapping[str, Any]) -> Chunk:
    raw_headings = metadata.get("headings", "[]")
    headings = json.loads(raw_headings) if isinstance(raw_headings, str) else list(raw_headings)
    return Chunk(
        id=chunk_id,
        text=document,
        source=str(metadata.get("source", "")),
        headings=[str(h) for h in headings],
        index=int(metadata.get("index", 0)),
    )
