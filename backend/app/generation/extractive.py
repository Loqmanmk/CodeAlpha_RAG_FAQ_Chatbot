"""Extractive answers: reply with the best FAQ's curated answer, word for word."""

from collections.abc import Sequence

from app.domain.models import AnswerMode, GeneratedAnswer, RetrievedFaq


class ExtractiveAnswerGenerator:
    """Strategy: no LLM, no cost, no hallucination.

    The default mode, so the assistant works fully without any API key.
    """

    @property
    def mode(self) -> AnswerMode:
        """Always extractive."""
        return "extractive"

    async def generate(self, query: str, sources: Sequence[RetrievedFaq]) -> GeneratedAnswer:
        """Return the answer of the highest-scoring FAQ."""
        del query  # the curated answer does not depend on the wording of the question
        return GeneratedAnswer(text=sources[0].faq.answer, mode=self.mode)
