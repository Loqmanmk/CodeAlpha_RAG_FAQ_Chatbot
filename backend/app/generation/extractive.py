"""Extractive answers: reply with the best FAQ's curated answer, word for word."""

from collections.abc import AsyncIterator, Sequence

from app.domain.models import (
    AnswerDelta,
    AnswerMode,
    ConversationTurn,
    GeneratedAnswer,
    RetrievedFaq,
)


class ExtractiveAnswerGenerator:
    """Strategy: no LLM, no cost, no hallucination.

    The default mode, so the assistant works fully without any API key. It is
    also the safety net the RAG generator falls back to when the LLM fails.
    """

    @property
    def mode(self) -> AnswerMode:
        """Always extractive."""
        return "extractive"

    def answer(self, sources: Sequence[RetrievedFaq]) -> GeneratedAnswer:
        """The curated answer of the highest-scoring FAQ (the others stay as related sources)."""
        return GeneratedAnswer(text=sources[0].faq.answer, mode=self.mode)

    async def stream(
        self,
        query: str,
        sources: Sequence[RetrievedFaq],
        history: Sequence[ConversationTurn] = (),
    ) -> AsyncIterator[AnswerDelta | GeneratedAnswer]:
        """Nothing to stream: the answer is ready at once."""
        del query, history  # the curated answer doesn't depend on the wording or the past
        yield self.answer(sources)
