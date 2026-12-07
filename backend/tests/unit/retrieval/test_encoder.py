"""The sentence-transformers adapter, against a stub model (no download)."""

from typing import Any

import numpy as np

from app.retrieval.encoder import SentenceTransformerEncoder


class StubModel:
    def __init__(self) -> None:
        self.kwargs: dict[str, Any] = {}

    def get_embedding_dimension(self) -> int:
        return 4

    def encode(self, texts: list[str], **kwargs: Any) -> np.ndarray:  # type: ignore[type-arg]
        self.kwargs = kwargs
        return np.ones((len(texts), 4), dtype=np.float64) / 2


def test_encodes_normalized_float32_rows() -> None:
    model = StubModel()
    encoder = SentenceTransformerEncoder(model)  # type: ignore[arg-type]
    vectors = encoder.encode(["a", "b"])
    assert encoder.dimension == 4
    assert vectors.shape == (2, 4)
    assert vectors.dtype == np.float32
    assert model.kwargs["normalize_embeddings"] is True
    assert model.kwargs["show_progress_bar"] is False


def test_empty_input_skips_the_model() -> None:
    model = StubModel()
    vectors = SentenceTransformerEncoder(model).encode([])  # type: ignore[arg-type]
    assert vectors.shape == (0, 4)
    assert model.kwargs == {}
