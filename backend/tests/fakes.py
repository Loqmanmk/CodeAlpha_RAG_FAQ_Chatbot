"""Hand-written test doubles for the domain Protocols."""

import re
from collections.abc import AsyncIterator, Iterable, Sequence

import numpy as np
from numpy.typing import NDArray

from app.domain.models import (
    AnswerDelta,
    AnswerMode,
    ConversationTurn,
    Faq,
    FaqCategory,
    GeneratedAnswer,
    RetrievedFaq,
    faq_fingerprint,
)
from app.generation.llm_clients.base import LlmChunk, LlmError
from app.generation.prompts import ChatTurn

_WORD = re.compile(r"[a-z0-9]+")


def make_faq(faq_id: int, question: str, answer: str = "", tags: tuple[str, ...] = ()) -> Faq:
    return Faq(
        id=faq_id,
        question=question,
        answer=answer or f"Answer number {faq_id}.",
        category=FaqCategory.ORDERS,
        tags=tags,
    )


def retrieved(faq: Faq, score: float, retriever: str = "fake") -> RetrievedFaq:
    return RetrievedFaq(faq=faq, score=score, retriever=retriever)


class FakePreprocessor:
    """Lowercase word split: predictable, no model needed."""

    def tokens(self, text: str) -> list[str]:
        return _WORD.findall(text.lower())

    def tokens_many(self, texts: Iterable[str]) -> list[list[str]]:
        return [self.tokens(t) for t in texts]

    def normalize(self, text: str) -> str:
        return " ".join(self.tokens(text))


class FakeEncoder:
    """Bag-of-words vectors through a fixed vocabulary: shared words => similar vectors.

    Synonyms can be declared so tests can show semantic matching without
    shared words (e.g. "parcel" ~ "package").
    """

    def __init__(self, vocabulary: Sequence[str], synonyms: dict[str, str] | None = None) -> None:
        self._slots = {word: i for i, word in enumerate(vocabulary)}
        self._synonyms = synonyms or {}
        self.calls = 0

    @property
    def dimension(self) -> int:
        return len(self._slots)

    def encode(self, texts: Sequence[str]) -> NDArray[np.float32]:
        self.calls += 1
        matrix = np.zeros((len(texts), self.dimension), dtype=np.float32)
        for row, text in enumerate(texts):
            for word in _WORD.findall(text.lower()):
                slot = self._slots.get(self._synonyms.get(word, word))
                if slot is not None:
                    matrix[row, slot] += 1.0
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        return np.divide(matrix, norms, out=np.zeros_like(matrix), where=norms > 0)


class FakeRetriever:
    """Returns canned results and records the calls it received."""

    def __init__(self, results: Sequence[RetrievedFaq] = (), name: str = "fake") -> None:
        self.results = list(results)
        self.calls: list[tuple[str, int]] = []
        self.rebuilt_with: list[Sequence[Faq]] = []
        self._name = name
        self._version = faq_fingerprint(())

    @property
    def name(self) -> str:
        return self._name

    @property
    def size(self) -> int:
        return len({r.faq.id for r in self.results})

    @property
    def version(self) -> str:
        return self._version

    def rebuild(self, faqs: Sequence[Faq]) -> None:
        self.rebuilt_with.append(faqs)
        self._version = faq_fingerprint(faqs)

    def retrieve(self, query: str, k: int) -> list[RetrievedFaq]:
        self.calls.append((query, k))
        return self.results[:k]


class FakeGenerator:
    """Echoes the top source with a recognizable prefix; can script deltas and the result."""

    def __init__(
        self,
        deltas: Sequence[str] = (),
        result: GeneratedAnswer | None = None,
        mode: AnswerMode = "extractive",
    ) -> None:
        self.calls: list[tuple[str, int]] = []
        self.histories: list[tuple[ConversationTurn, ...]] = []
        self._deltas = deltas
        self._result = result
        self._mode = mode

    @property
    def mode(self) -> AnswerMode:
        return self._mode

    async def stream(
        self,
        query: str,
        sources: Sequence[RetrievedFaq],
        history: Sequence[ConversationTurn] = (),
    ) -> AsyncIterator[AnswerDelta | GeneratedAnswer]:
        self.calls.append((query, len(sources)))
        self.histories.append(tuple(history))
        for text in self._deltas:
            yield AnswerDelta(text=text)
        yield self._result or GeneratedAnswer(text=f"generated:{sources[0].faq.id}", mode=self.mode)


class FakeLlmClient:
    """Streams scripted chunks; can fail before or after some output."""

    def __init__(
        self,
        chunks: Sequence[LlmChunk] = (),
        fail_after: int | None = None,
    ) -> None:
        self._chunks = chunks
        self._fail_after = fail_after
        self.received: list[list[ChatTurn]] = []
        self.closed = False

    @property
    def name(self) -> str:
        return "fake-llm"

    async def stream_chat(
        self, messages: Sequence[ChatTurn], *, max_tokens: int, temperature: float
    ) -> AsyncIterator[LlmChunk]:
        self.received.append(list(messages))
        for index, chunk in enumerate(self._chunks):
            if self._fail_after is not None and index >= self._fail_after:
                break
            yield chunk
        if self._fail_after is not None:
            msg = "fake provider outage"
            raise LlmError(msg)

    async def aclose(self) -> None:
        self.closed = True


class DictCache:
    """In-memory cache without expiry, recording every write."""

    def __init__(self) -> None:
        self.data: dict[str, str] = {}
        self.writes: list[tuple[str, int]] = []

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        self.data[key] = value
        self.writes.append((key, ttl_seconds))
