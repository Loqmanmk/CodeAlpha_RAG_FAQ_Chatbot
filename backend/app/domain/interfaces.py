"""Small, single-purpose abstractions (Interface Segregation).

Services depend on these Protocols, never on spaCy or scikit-learn directly,
so implementations can be swapped or faked in tests.
"""

from collections.abc import AsyncIterator, Iterable, Sequence
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from app.domain.models import (
    AnswerDelta,
    AnswerMode,
    ConversationTurn,
    Faq,
    FaqCategory,
    FaqDraft,
    FeedbackSummary,
    GeneratedAnswer,
    ReplyRecord,
    RetrievedFaq,
)


class TextPreprocessor(Protocol):
    """Turns raw text into normalized terms ready for matching."""

    def tokens(self, text: str) -> list[str]:
        """Return the normalized terms of one text."""
        ...

    def tokens_many(self, texts: Iterable[str]) -> list[list[str]]:
        """Batch version of ``tokens``; faster when indexing a whole dataset."""
        ...

    def normalize(self, text: str) -> str:
        """Return the normalized terms joined by single spaces."""
        ...


class FaqSource(Protocol):
    """Somewhere FAQs can be read from (seed file, database...)."""

    def load(self) -> Sequence[Faq]:
        """Return every FAQ, validated."""
        ...


class FaqRepository(Protocol):
    """Durable storage for FAQs (Repository pattern). Methods are blocking."""

    def search(self, query: str | None = None, category: FaqCategory | None = None) -> list[Faq]:
        """FAQs ordered by id, optionally filtered by text (any field) and category."""
        ...

    def get(self, faq_id: int) -> Faq:
        """One FAQ; raises ``NotFoundError`` if it does not exist."""
        ...

    def create(self, draft: FaqDraft) -> Faq:
        """Store a new FAQ; raises ``DuplicateQuestionError`` on a repeated question."""
        ...

    def update(self, faq_id: int, draft: FaqDraft) -> Faq:
        """Replace a FAQ's content."""
        ...

    def delete(self, faq_id: int) -> None:
        """Remove a FAQ."""
        ...

    def count(self) -> int:
        """Number of stored FAQs."""
        ...

    def seed(self, faqs: Sequence[Faq]) -> int:
        """Insert ``faqs`` (keeping ids) only if storage is empty; return how many."""
        ...


class FeedbackRepository(Protocol):
    """Durable storage for answer ratings (Repository pattern). Methods are blocking."""

    def save(self, message_id: str, helpful: bool, reply: ReplyRecord) -> None:
        """Store a rating; rating the same reply again replaces the earlier vote."""
        ...

    def summary(self, limit: int) -> FeedbackSummary:
        """Totals, plus the FAQs whose answers were most often rated unhelpful."""
        ...


class Retriever(Protocol):
    """Finds the FAQs most similar to a query (Strategy).

    Contract for every implementation: scores in [0, 1], best first, at most
    ``k`` items, and only FAQs with a score above zero.
    """

    @property
    def name(self) -> str:
        """Short identifier shown in responses and logs (e.g. "tfidf")."""
        ...

    def retrieve(self, query: str, k: int) -> list[RetrievedFaq]:
        """Return up to ``k`` matches for ``query``."""
        ...


class Indexable(Protocol):
    """Something that keeps a search index over the FAQs."""

    @property
    def size(self) -> int:
        """Number of FAQs currently indexed."""
        ...

    @property
    def version(self) -> str:
        """Fingerprint of the indexed content; changes whenever the FAQs change."""
        ...

    def rebuild(self, faqs: Sequence[Faq]) -> None:
        """Replace the index with one built from ``faqs``."""
        ...


class IndexedRetriever(Retriever, Indexable, Protocol):
    """A retriever that owns its index (the usual case)."""


class TextEncoder(Protocol):
    """Maps texts to dense vectors (sentence embeddings)."""

    @property
    def dimension(self) -> int:
        """Length of every vector."""
        ...

    def encode(self, texts: Sequence[str]) -> NDArray[np.float32]:
        """Return one L2-normalized row per text, so a dot product is a cosine."""
        ...


class Cache(Protocol):
    """Key-value store with expiry (in-memory by default, Redis when scaled out).

    Values are strings (JSON) so every backend can store them as-is.
    """

    async def get(self, key: str) -> str | None:
        """Return the value, or None when missing or expired."""
        ...

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        """Store ``value`` for ``ttl_seconds``."""
        ...


class AnswerGenerator(Protocol):
    """Turns the retrieved FAQs into the reply text (Strategy)."""

    @property
    def mode(self) -> AnswerMode:
        """How answers are produced, reported by the health endpoint."""
        ...

    def stream(
        self,
        query: str,
        sources: Sequence[RetrievedFaq],
        history: Sequence[ConversationTurn] = (),
    ) -> AsyncIterator[AnswerDelta | GeneratedAnswer]:
        """Yield text deltas as they are written, then exactly one final ``GeneratedAnswer``.

        ``sources`` is never empty; ``history`` (oldest first) helps resolve
        follow-ups like "how long does it take?". Implementations never raise
        for provider failures: they fall back to a safe answer instead.
        """
        ...
