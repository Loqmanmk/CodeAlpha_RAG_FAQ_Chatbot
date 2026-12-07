"""Response and request schemas shared by v1 routers.

API schemas are separate from domain models so the public contract can stay
stable while the internals evolve; ``from_domain`` does the mapping.
"""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.domain.models import AnswerMode, ChatResponse, FaqCategory, RetrievedFaq

MESSAGE_MAX_CHARS = 500
SESSION_ID_PATTERN = r"^[A-Za-z0-9_-]{8,64}$"


class ApiModel(BaseModel):
    """Base for API schemas: immutable and strict about unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ErrorBody(ApiModel):
    """Machine-readable code plus a human-friendly message."""

    code: str
    message: str


class ErrorResponse(ApiModel):
    """The single error envelope every endpoint returns on failure."""

    error: ErrorBody


class HealthResponse(ApiModel):
    """Liveness plus a few cheap facts about the running instance."""

    status: Literal["ok"]
    version: str
    environment: str
    index_size: int
    mode: AnswerMode


class ReadinessResponse(ApiModel):
    """Readiness: dependencies (models, index) are loaded."""

    status: Literal["ready"]


# ------------------------------------------------------------------ chat


class ChatRequest(ApiModel):
    """A user message. Whitespace is trimmed before the length checks."""

    message: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=MESSAGE_MAX_CHARS),
    ]
    session_id: Annotated[str, StringConstraints(pattern=SESSION_ID_PATTERN)] | None = None


class SourceOut(ApiModel):
    """A matched FAQ, without its answer (the answer is in the reply itself)."""

    id: int
    question: str
    category: FaqCategory
    score: float = Field(ge=0.0, le=1.0)
    retriever: str

    @classmethod
    def from_domain(cls, item: RetrievedFaq) -> Self:
        """Map a domain result to the public shape."""
        return cls(
            id=item.faq.id,
            question=item.faq.question,
            category=item.faq.category,
            score=item.score,
            retriever=item.retriever,
        )


class ChatResponseOut(ApiModel):
    """One bot reply, ready to render."""

    answer: str
    confidence: float = Field(ge=0.0, le=1.0)
    sources: list[SourceOut]
    suggestions: list[str]
    is_fallback: bool
    mode: AnswerMode

    @classmethod
    def from_domain(cls, response: ChatResponse) -> Self:
        """Map the service result to the public shape."""
        return cls(
            answer=response.answer,
            confidence=response.confidence,
            sources=[SourceOut.from_domain(s) for s in response.sources],
            suggestions=list(response.suggestions),
            is_fallback=response.is_fallback,
            mode=response.mode,
        )
