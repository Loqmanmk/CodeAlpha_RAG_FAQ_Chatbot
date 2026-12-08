"""The chat use case: question in, grounded answer (or a helpful fallback) out."""

import asyncio
import hashlib
import time
import uuid
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass

from pydantic import ValidationError

from app.core.exceptions import CacheError
from app.core.logging import get_logger
from app.domain.interfaces import AnswerGenerator, Cache, IndexedRetriever
from app.domain.models import (
    AnswerDelta,
    ChatResponse,
    ConversationTurn,
    GeneratedAnswer,
    RetrievedFaq,
)
from app.services.conversation import ConversationMemory, contextualize, retrieve_in_context
from app.services.feedback_service import ReplyLog
from app.services.messages import LOW_CONFIDENCE_ANSWER, NO_MATCH_ANSWER

logger = get_logger(__name__)

CACHE_KEY_PREFIX = "chat:v1"
CACHE_KEY_HASH_CHARS = 32


@dataclass(frozen=True, slots=True)
class ChatDone:
    """The final, complete reply (always the last event of a chat stream)."""

    response: ChatResponse
    cache_hit: bool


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
        *,
        memory: ConversationMemory | None = None,
        replies: ReplyLog | None = None,
    ) -> None:
        self._retriever = retriever
        self._generator = generator
        self._policy = policy
        self._cache = cache
        self._cache_ttl = cache_ttl_seconds
        self._memory = memory
        self._replies = replies

    async def answer(self, message: str, session_id: str | None = None) -> ChatResponse:
        """Answer one user message (the non-streaming view of ``stream``)."""
        async for event in self.stream(message, session_id):
            if isinstance(event, ChatDone):
                return event.response
        msg = "chat stream ended without a final answer"  # pragma: no cover - stream contract
        raise RuntimeError(msg)  # pragma: no cover

    async def stream(
        self, message: str, session_id: str | None = None
    ) -> AsyncIterator[AnswerDelta | ChatDone]:
        """Yield the answer as it is written, then exactly one ``ChatDone``.

        ``ChatDone.response`` is authoritative: if the LLM failed half-way and
        the service fell back, its text replaces whatever was streamed. With a
        ``session_id``, recent turns help answer follow-up questions.
        """
        started = time.perf_counter()
        history = await self._memory.recent(session_id) if self._memory else ()
        key = self._cache_key(contextualize(message, history), history)
        response = await self._cached(key)
        cache_hit = response is not None
        used_context = False

        if response is None:
            # Retrieval runs spaCy, the embedding model and matrix maths: CPU
            # work stays in a worker thread so the event loop keeps serving.
            results, used_context = await asyncio.to_thread(
                retrieve_in_context,
                self._retriever,
                message,
                history,
                self._policy.retrieval_k,
                self._memory.context_margin if self._memory else 0.0,
            )
            best = results[0] if results else None
            if best is not None and best.score >= self._policy.confidence_threshold:
                sources = results[: self._policy.top_k]
                generated: GeneratedAnswer | None = None
                async for event in self._generator.stream(message, sources, history):
                    if isinstance(event, AnswerDelta):
                        yield event
                    else:
                        generated = event
                response = self._compose(generated, results, sources)
            else:
                response = self._fallback(results)
            # A degraded answer (LLM down -> extractive) is not cached: retry the LLM next time.
            if response.mode == self._generator.mode:
                await self._store(key, response)

        # Every delivered reply gets its own id, even when it came from the cache.
        response = response.model_copy(update={"message_id": str(uuid.uuid4())})
        if self._replies:
            await self._replies.remember(response)
        if self._memory:
            await self._memory.remember(
                session_id, ConversationTurn(question=message, answer=response.answer)
            )

        logger.info(
            "chat_answered",
            retriever=self._retriever.name,
            mode=response.mode,
            is_fallback=response.is_fallback,
            top_score=response.confidence,
            top_faq_id=response.sources[0].faq.id if response.sources else None,
            source_count=len(response.sources),
            suggestion_count=len(response.suggestions),
            cache_hit=cache_hit,
            history_turns=len(history),
            used_context=used_context,
            message_chars=len(message),
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        yield ChatDone(response=response, cache_hit=cache_hit)

    # ---------------------------------------------------------------- policy

    def _compose(
        self,
        generated: GeneratedAnswer | None,
        results: list[RetrievedFaq],
        sources: list[RetrievedFaq],
    ) -> ChatResponse:
        if generated is None:  # pragma: no cover - generators always end with an answer
            msg = "answer generator ended without a final answer"
            raise RuntimeError(msg)
        if generated.declined:
            # The LLM read the FAQs and found no answer: offer suggestions, don't guess.
            return self._fallback(results)
        shown = sources
        if generated.cited_faq_ids is not None:
            cited = set(generated.cited_faq_ids)
            shown = [s for s in sources if s.faq.id in cited] or sources
        return ChatResponse(
            answer=generated.text,
            confidence=results[0].score,
            sources=tuple(shown),
            suggestions=(),
            is_fallback=False,
            mode=generated.mode,
        )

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

    def _cache_key(self, query: str, history: Sequence[ConversationTurn]) -> str:
        """Same question + same FAQs + same policy => same answer.

        The index fingerprint changes when FAQs change, so stale answers are
        never served after an edit, on any instance. ``query`` already carries
        the previous question for follow-ups; a RAG answer may also depend on
        the earlier answers, so the whole history is part of its key.
        """
        normalized = " ".join(query.casefold().split())
        context = ""
        if self._generator.mode == "rag" and history:
            context = "|".join(f"{t.question}\x1f{t.answer}" for t in history)
        material = f"{self._policy}|{self._generator.mode}|{normalized}|{context}"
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
