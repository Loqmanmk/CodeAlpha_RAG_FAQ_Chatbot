"""Hand-written test doubles for the domain Protocols."""

import re
from collections.abc import Iterable, Sequence

from app.domain.models import AnswerMode, Faq, FaqCategory, GeneratedAnswer, RetrievedFaq

_WORD = re.compile(r"[a-z0-9]+")


def make_faq(faq_id: int, question: str, answer: str = "", tags: tuple[str, ...] = ()) -> Faq:
    return Faq(
        id=faq_id,
        question=question,
        answer=answer or f"Answer number {faq_id}.",
        category=FaqCategory.ORDERS,
        tags=tags,
    )


class FakePreprocessor:
    """Lowercase word split: predictable, no model needed."""

    def tokens(self, text: str) -> list[str]:
        return _WORD.findall(text.lower())

    def tokens_many(self, texts: Iterable[str]) -> list[list[str]]:
        return [self.tokens(t) for t in texts]

    def normalize(self, text: str) -> str:
        return " ".join(self.tokens(text))


class FakeRetriever:
    """Returns canned results and records the calls it received."""

    def __init__(self, results: Sequence[RetrievedFaq] = ()) -> None:
        self.results = list(results)
        self.calls: list[tuple[str, int]] = []

    @property
    def name(self) -> str:
        return "fake"

    def retrieve(self, query: str, k: int) -> list[RetrievedFaq]:
        self.calls.append((query, k))
        return self.results[:k]


class FakeGenerator:
    """Echoes the top source with a recognizable prefix."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, int]] = []

    @property
    def mode(self) -> AnswerMode:
        return "extractive"

    async def generate(self, query: str, sources: Sequence[RetrievedFaq]) -> GeneratedAnswer:
        self.calls.append((query, len(sources)))
        return GeneratedAnswer(text=f"generated:{sources[0].faq.id}", mode=self.mode)


def retrieved(faq: Faq, score: float) -> RetrievedFaq:
    return RetrievedFaq(faq=faq, score=score, retriever="fake")
