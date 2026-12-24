"""Batched sentence-transformers embedding wrapper (MiniLM by default)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


class Embedder:
    """Thin wrapper around a SentenceTransformer model with batched encode.

    The underlying model is loaded lazily on the first ``encode`` call so
    importing the RAG package (or running commands like ``kb-show``) avoids
    paying the PyTorch/model initialization cost upfront.
    """

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        *,
        normalize: bool = True,
    ) -> None:
        self.model_name = model_name
        self.normalize = normalize
        self._model: Any = None

    def _get_model(self) -> Any:
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self.model_name)
        return self._model

    def encode(self, texts: Sequence[str], batch_size: int = 64) -> list[list[float]]:
        """Return a list of embedding vectors, one per input text."""
        if batch_size <= 0:
            raise ValueError("batch_size must be positive")
        if not texts:
            return []

        model = self._get_model()
        raw = model.encode(
            list(texts),
            batch_size=batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
            normalize_embeddings=self.normalize,
        )
        rows = raw.tolist() if hasattr(raw, "tolist") else raw
        return [[float(v) for v in row] for row in rows]

    def encode_one(self, text: str) -> list[float]:
        """Encode a single text string into one embedding vector."""
        return self.encode([text])[0]
