"""RAG answers: an LLM rewrites the retrieved FAQs into one natural reply."""

import time
from collections.abc import AsyncIterator, Sequence

from app.core.logging import get_logger
from app.domain.models import (
    AnswerDelta,
    AnswerMode,
    ConversationTurn,
    GeneratedAnswer,
    RetrievedFaq,
)
from app.generation.extractive import ExtractiveAnswerGenerator
from app.generation.llm_clients.base import LlmClient, LlmError
from app.generation.prompts import (
    NO_ANSWER,
    build_messages,
    cited_numbers,
    is_no_answer,
    strip_citations,
)

logger = get_logger(__name__)


class LlmAnswerGenerator:
    """Strategy: grounded generation, with the extractive answer as a safety net.

    The model only sees the retrieved FAQs (never the whole knowledge base),
    must cite them, and may decline. Any provider failure (timeout, outage,
    bad key) falls back to the curated FAQ answer, so the chat never breaks.
    """

    def __init__(
        self,
        client: LlmClient,
        *,
        max_tokens: int,
        temperature: float,
        fallback: ExtractiveAnswerGenerator | None = None,
    ) -> None:
        self._client = client
        self._max_tokens = max_tokens
        self._temperature = temperature
        self._fallback = fallback or ExtractiveAnswerGenerator()

    @property
    def mode(self) -> AnswerMode:
        """Answers are generated (RAG) when the provider is healthy."""
        return "rag"

    async def stream(
        self,
        query: str,
        sources: Sequence[RetrievedFaq],
        history: Sequence[ConversationTurn] = (),
    ) -> AsyncIterator[AnswerDelta | GeneratedAnswer]:
        """Stream the model's words, then the final, citation-checked answer."""
        started = time.perf_counter()
        parts: list[str] = []
        prompt_tokens: int | None = None
        completion_tokens: int | None = None
        try:
            async for chunk in self._client.stream_chat(
                build_messages(query, sources, history),
                max_tokens=self._max_tokens,
                temperature=self._temperature,
            ):
                prompt_tokens = chunk.prompt_tokens or prompt_tokens
                completion_tokens = chunk.completion_tokens or completion_tokens
                if chunk.text:
                    parts.append(chunk.text)
                    yield AnswerDelta(text=chunk.text)
        except LlmError as exc:
            # Never fail the user: the curated answer is always correct, if less fluent.
            logger.warning(
                "llm_failed_fallback_extractive",
                provider=self._client.name,
                reason=str(exc),
                chars_streamed=sum(map(len, parts)),
            )
            yield self._fallback.answer(sources)
            return

        text = "".join(parts).strip()
        logger.info(
            "llm_answered",
            provider=self._client.name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            answer_chars=len(text),
            latency_ms=round((time.perf_counter() - started) * 1000, 1),
        )
        yield self._finalize(text, sources)

    def _finalize(self, text: str, sources: Sequence[RetrievedFaq]) -> GeneratedAnswer:
        if not text:
            logger.warning("llm_empty_answer_fallback_extractive", provider=self._client.name)
            return self._fallback.answer(sources)
        if is_no_answer(text):
            return GeneratedAnswer(text=NO_ANSWER, mode=self.mode, declined=True)
        numbers = cited_numbers(text, len(sources))
        cited = tuple(sources[n - 1].faq.id for n in numbers) or None
        return GeneratedAnswer(text=strip_citations(text), mode=self.mode, cited_faq_ids=cited)
