"""Sentence embeddings with sentence-transformers (Adapter to ``TextEncoder``)."""

from collections.abc import Sequence
from functools import lru_cache

import numpy as np
from numpy.typing import NDArray
from sentence_transformers import SentenceTransformer

ENCODE_BATCH_SIZE = 32


@lru_cache(maxsize=2)
def load_sentence_model(name: str) -> SentenceTransformer:
    """Load the model once per process (it is large and read-only).

    Weights are cached under ``HF_HOME`` (a named Docker volume), so they are
    downloaded only on the very first start.
    """
    return SentenceTransformer(name, device="cpu")


class SentenceTransformerEncoder:
    """Adapts a ``SentenceTransformer`` to the ``TextEncoder`` protocol."""

    def __init__(self, model: SentenceTransformer) -> None:
        self._model = model
        dimension = model.get_embedding_dimension()
        if dimension is None:  # pragma: no cover - every supported model reports it
            msg = "The embedding model does not report its vector size."
            raise ValueError(msg)
        self._dimension = int(dimension)

    @property
    def dimension(self) -> int:
        """Length of each embedding vector (384 for all-MiniLM-L6-v2)."""
        return self._dimension

    def encode(self, texts: Sequence[str]) -> NDArray[np.float32]:
        """Embed and L2-normalize, so inner product equals cosine similarity."""
        if not texts:
            return np.zeros((0, self._dimension), dtype=np.float32)
        vectors = self._model.encode(
            list(texts),
            batch_size=ENCODE_BATCH_SIZE,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(vectors, dtype=np.float32)
