"""The chat use case: question in, grounded answer out."""

import asyncio
import time

from app.core.logging import get_logger
from app.domain.interfaces import AnswerGenerator, Retriever
from app.domain.models import ChatResponse, RetrievedFaq
from app.services.messages import NO_MATCH_ANSWER

logger = get_logger(__name__)


class ChatService:
    """Orchestrates retrieval and answer generation, and nothing else (SRP).

    It depends only on the ``Retriever`` and ``AnswerGenerator`` abstractions,
    injected through the constructor, so swapping TF-IDF for a hybrid
    retriever or extractive answers for RAG never changes this class.
    """

    def __init__(self, retriever: Retriever, generator: AnswerGenerator, top_k: int) -> None:
        self._retriever = retriever
        self._generator = generator
        self._top_k = top_k

    async def answer(self, message: str) -> ChatResponse:
        """Answer one user message."""
        started = time.perf_counter()
        # Retrieval runs spaCy and matrix maths: CPU work stays off the event loop.
        sources = await asyncio.to_thread(self._retriever.retrieve, message, self._top_k)
        response = await self._answer_from(message, sources) if sources else self._no_match()
        logger.info(
            "chat_answered",
            retriever=self._retriever.name,
            mode=response.mode,
            is_fallback=response.is_fallback,
            top_score=response.confidence,
            top_faq_id=sources[0].faq.id if sources else None,
            result_count=len(sources),
            message_chars=len(message),
            latency_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        return response

    async def _answer_from(self, message: str, sources: list[RetrievedFaq]) -> ChatResponse:
        generated = await self._generator.generate(message, sources)
        return ChatResponse(
            answer=generated.text,
            confidence=sources[0].score,
            sources=tuple(sources),
            suggestions=(),
            is_fallback=False,
            mode=generated.mode,
        )

    @staticmethod
    def _no_match() -> ChatResponse:
        return ChatResponse(
            answer=NO_MATCH_ANSWER,
            confidence=0.0,
            sources=(),
            suggestions=(),
            is_fallback=True,
            mode="extractive",
        )
