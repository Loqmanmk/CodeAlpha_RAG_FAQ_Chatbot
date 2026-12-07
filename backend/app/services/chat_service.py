"""The chat use case: question in, grounded answer (or a helpful fallback) out."""

import asyncio
import hashlib
import time
from dataclasses import dataclass

from pydantic import ValidationError

from app.core.exceptions import CacheError
from app.core.logging import get_logger
from app.domain.interfaces import AnswerGenerator, Cache, IndexedRetriever
from app.domain.models import ChatResponse, RetrievedFaq
from app.services.messages import LOW_CONFIDENCE_ANSWER, NO_MATCH_ANSWER

logger = get_logger(__name__)

CACHE_KEY_PREFIX = "chat:v1"
CACHE_KEY_HASH_CHARS = 32


@dataclass(frozen=True, slots=True)
class AnswerPolicy:
    """When to answer, how many sources to show and which suggestions to offer."""

    top_k: int
    confidence_threshold: float
    suggestion_count: int
    suggestion_min_score: float

    @property
    def retrieval_k(self) -> int:
        """Enough results for both the sources and the suggestions."""
        return max(self.top_k, self.suggestion_count)


class ChatService:
    """Orchestrates caching, retrieval and answer generation, and nothing else (SRP).

    It depends only on abstractions (``IndexedRetriever``, ``AnswerGenerator``,
    ``Cache``) injected through the constructor, so swapping TF-IDF for the
    hybrid retriever, extractive answers for RAG, or memory for Redis never
    changes this class.
    """

    def __init__(
        self,
        retriever: IndexedRetriever,
        generator: AnswerGenerator,
        policy: AnswerPolicy,
        cache: Cache,
        cache_ttl_seconds: int,
    ) -> None:
        self._retriever = retriever
        self._generator = generator
        self._policy = policy
        self._cache = cache
        self._cache_ttl = cache_ttl_seconds

    async def answer(self, message: str) -> ChatResponse:
        """Answer one user message, from the cache when possible."""
        started = time.perf_counter()
        key = self._cache_key(message)
        response = await self._cached(key)
        cache_hit = response is not None

        if response is None:
            # Retrieval runs spaCy, the embedding model and matrix maths: CPU
            # work stays in a worker thread so the event loop keeps serving.
            results = await asyncio.to_thread(
                self._retriever.retrieve, message, self._policy.retrieval_k
            )
            response = await self._respond(message, results)
            await self._store(key, response)

        top_faq_id = response.sources[0].faq.id if response.sources else None

        logger.info(
            "chat_answered",
            retriever=self._retriever.name,
            mode=response.mode,
            is_fallback=response.is_fallback,
            top_score=response.confidence,
            top_faq_id=top_faq_id,
            suggestion_count=len(response.suggestions),
            cache_hit=cache_hit,
            message_chars=len(message),
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        return response

    # ---------------------------------------------------------------- policy

    async def _respond(self, message: str, results: list[RetrievedFaq]) -> ChatResponse:
        best = results[0] if results else None
        if best is not None and best.score >= self._policy.confidence_threshold:
            sources = results[: self._policy.top_k]
            generated = await self._generator.generate(message, sources)
            return ChatResponse(
                answer=generated.text,
                confidence=best.score,
                sources=tuple(sources),
                suggestions=(),
                is_fallback=False,
                mode=generated.mode,
            )
        return self._fallback(results)

    def _fallback(self, results: list[RetrievedFaq]) -> ChatResponse:
        """Don't guess: say so, and offer the closest questions as "Did you mean…?"."""
        suggestions = tuple(
            item.faq.question
            for item in results[: self._policy.suggestion_count]
            if item.score >= self._policy.suggestion_min_score
        )
        return ChatResponse(
            answer=LOW_CONFIDENCE_ANSWER if suggestions else NO_MATCH_ANSWER,
            confidence=results[0].score if results else 0.0,
            sources=(),
            suggestions=suggestions,
            is_fallback=True,
            mode=self._generator.mode,
        )

    # ---------------------------------------------------------------- cache

    def _cache_key(self, message: str) -> str:
        """Same question + same FAQs + same policy => same answer.

        The index fingerprint changes when FAQs change, so stale answers are
        never served after an edit, on any instance.
        """
        normalized = " ".join(message.casefold().split())
        material = f"{self._policy}|{self._generator.mode}|{normalized}"
        digest = hashlib.sha256(material.encode()).hexdigest()[:CACHE_KEY_HASH_CHARS]
        return f"{CACHE_KEY_PREFIX}:{self._retriever.version}:{digest}"

    async def _cached(self, key: str) -> ChatResponse | None:
        if self._cache_ttl == 0:
            return None
        try:
            raw = await self._cache.get(key)
            return ChatResponse.model_validate_json(raw) if raw else None
        except (ValidationError, CacheError) as exc:
            # A broken cache must never break the chat: fall through to retrieval.
            logger.warning("cache_read_failed", error_type=type(exc).__name__)
            return None

    async def _store(self, key: str, response: ChatResponse) -> None:
        if self._cache_ttl == 0:
            return
        try:
            await self._cache.set(key, response.model_dump_json(), self._cache_ttl)
        except CacheError as exc:
            logger.warning("cache_write_failed", error_type=type(exc).__name__)
