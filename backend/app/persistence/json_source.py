"""Seed FAQs from a JSON file.

The JSON file is the curated seed dataset. It is validated with the same
domain model the API uses, so a typo in the data fails at startup, not when
a user happens to ask about it.
"""

from collections import Counter
from collections.abc import Sequence
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from app.core.exceptions import InvalidDatasetError
from app.domain.models import Faq

_FAQ_LIST = TypeAdapter(list[Faq])


class JsonFaqSource:
    """Read and validate FAQs from a JSON array on disk (implements ``FaqSource``)."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> Sequence[Faq]:
        """Return all FAQs, rejecting unreadable files, bad records and duplicates."""
        try:
            raw = self._path.read_bytes()
        except OSError as exc:
            msg = f"FAQ dataset not readable at {self._path}"
            raise InvalidDatasetError(msg) from exc

        try:
            faqs = _FAQ_LIST.validate_json(raw)
        except ValidationError as exc:
            msg = f"FAQ dataset at {self._path} is invalid: {exc.error_count()} error(s)"
            raise InvalidDatasetError(msg) from exc

        _ensure_unique(faqs)
        return faqs


def _ensure_unique(faqs: Sequence[Faq]) -> None:
    """Duplicate ids or questions would make retrieval results ambiguous."""
    ids = Counter(faq.id for faq in faqs)
    questions = Counter(faq.question.casefold().strip() for faq in faqs)
    dup_ids = sorted(i for i, n in ids.items() if n > 1)
    dup_questions = sorted(q for q, n in questions.items() if n > 1)
    if dup_ids or dup_questions:
        msg = f"FAQ dataset has duplicates: ids={dup_ids} questions={dup_questions}"
        raise InvalidDatasetError(msg)
