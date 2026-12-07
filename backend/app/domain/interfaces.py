"""Small, single-purpose abstractions (Interface Segregation).

Services depend on these Protocols, never on spaCy or scikit-learn directly,
so implementations can be swapped or faked in tests.
"""

from collections.abc import Iterable, Sequence
from typing import Protocol

from app.domain.models import Faq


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
