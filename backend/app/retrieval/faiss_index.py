"""Exact cosine search over normalized vectors with FAISS."""

import faiss
import numpy as np
from numpy.typing import NDArray


class FaissVectorIndex:
    """Flat inner-product index: exact, and fast enough for thousands of FAQs.

    Vectors must be L2-normalized (the encoder guarantees it), so the inner
    product is the cosine similarity. An approximate index (IVF, HNSW) could
    replace this class for very large datasets without touching the retriever.
    """

    def __init__(self, vectors: NDArray[np.float32]) -> None:
        dimension = vectors.shape[1]
        self._index = faiss.IndexFlatIP(dimension)
        if len(vectors):
            self._index.add(np.ascontiguousarray(vectors, dtype=np.float32))

    @property
    def size(self) -> int:
        """Number of stored vectors."""
        return int(self._index.ntotal)

    def scores(self, query: NDArray[np.float32]) -> NDArray[np.float32]:
        """Cosine similarity of one query vector against every stored vector, in insertion order."""
        if self.size == 0:
            return np.zeros(0, dtype=np.float32)
        distances, positions = self._index.search(
            np.ascontiguousarray(query.reshape(1, -1), dtype=np.float32), self.size
        )
        # FAISS returns results sorted by score; put them back in dataset order.
        ordered = np.zeros(self.size, dtype=np.float32)
        ordered[positions[0]] = distances[0]
        return ordered
