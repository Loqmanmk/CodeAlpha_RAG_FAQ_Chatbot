"""Semantic retrieval: sentence embeddings compared with cosine similarity."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np

from app.domain.interfaces import TextEncoder
from app.domain.models import Faq, RetrievedFaq, faq_fingerprint
from app.retrieval.faiss_index import FaissVectorIndex
from app.retrieval.ranking import top_k


def question_only(faq: Faq) -> str:
    """Embed the question alone: users ask questions, so question-to-question is closest."""
    return faq.question


def question_and_tags(faq: Faq) -> str:
    """Question plus curated keywords (e.g. "paypal"), which the question may not mention."""
    tags = ", ".join(tag.replace("-", " ") for tag in faq.tags)
    return f"{faq.question} ({tags})" if tags else faq.question


def question_and_answer(faq: Faq) -> str:
    """Question plus answer: more context, but long answers can blur the topic."""
    return f"{faq.question} {faq.answer}"


DOCUMENT_BUILDERS: dict[str, Callable[[Faq], str]] = {
    "question": question_only,
    "question_and_tags": question_and_tags,
    "question_and_answer": question_and_answer,
}


@dataclass(frozen=True, slots=True)
class _Index:
    """Immutable snapshot, replaced as a whole on rebuild."""

    faqs: tuple[Faq, ...]
    vectors: FaissVectorIndex
    version: str


class EmbeddingRetriever:
    """Strategy: match on meaning rather than shared words.

    "my parcel never arrived" and "My package says delivered but I can't
    find it" share no keyword but sit close in embedding space. Questions are
    embedded as written (not lemmatized): the model was trained on natural text.
    """

    def __init__(
        self,
        encoder: TextEncoder,
        max_query_chars: int,
        document: Callable[[Faq], str] = question_only,
    ) -> None:
        self._encoder = encoder
        self._max_query_chars = max_query_chars
        self._document = document
        empty = np.zeros((0, encoder.dimension), dtype=np.float32)
        self._index = _Index((), FaissVectorIndex(empty), faq_fingerprint(()))

    @property
    def name(self) -> str:
        """Identifier used in responses and logs."""
        return "embedding"

    @property
    def size(self) -> int:
        """Number of FAQs in the current index."""
        return len(self._index.faqs)

    @property
    def version(self) -> str:
        """Fingerprint of the indexed FAQs."""
        return self._index.version

    def rebuild(self, faqs: Sequence[Faq]) -> None:
        """Embed every FAQ document and swap in a new vector index."""
        vectors = self._encoder.encode([self._document(faq) for faq in faqs])
        self._index = _Index(tuple(faqs), FaissVectorIndex(vectors), faq_fingerprint(faqs))

    def retrieve(self, query: str, k: int) -> list[RetrievedFaq]:
        """Cosine similarity between the query embedding and every FAQ embedding."""
        index = self._index
        text = " ".join(query.split())[: self._max_query_chars]
        if not text or index.vectors.size == 0:
            return []
        query_vector = self._encoder.encode([text])[0]
        return top_k(index.vectors.scores(query_vector), index.faqs, k, self.name)
