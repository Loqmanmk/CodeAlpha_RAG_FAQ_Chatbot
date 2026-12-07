"""Small, single-purpose abstractions (Interface Segregation).

Services depend on these Protocols, never on spaCy or scikit-learn directly,
so implementations can be swapped or faked in tests.
"""

from collections.abc import Iterable, Sequence
from typing import Protocol

from app.domain.models import AnswerMode, Faq, GeneratedAnswer, RetrievedFaq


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

    def rebuild(self, faqs: Sequence[Faq]) -> None:
        """Replace the index with one built from ``faqs``."""
        ...


class IndexedRetriever(Retriever, Indexable, Protocol):
    """A retriever that owns its index (the usual case)."""


class AnswerGenerator(Protocol):
    """Turns the retrieved FAQs into the reply text (Strategy)."""

    @property
    def mode(self) -> AnswerMode:
        """How answers are produced, reported by the health endpoint."""
        ...

    async def generate(self, query: str, sources: Sequence[RetrievedFaq]) -> GeneratedAnswer:
        """Write an answer grounded in ``sources``; ``sources`` is never empty."""
        ...
