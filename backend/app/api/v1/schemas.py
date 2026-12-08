"""Response and request schemas shared by v1 routers.

API schemas are separate from domain models so the public contract can stay
stable while the internals evolve; ``from_domain`` does the mapping.
"""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.domain.models import (
    ANSWER_MAX_LENGTH,
    QUESTION_MAX_LENGTH,
    TAGS_MAX_COUNT,
    AnswerMode,
    ChatResponse,
    Faq,
    FaqCategory,
    FaqDraft,
    FeedbackSummary,
    RetrievedFaq,
    Tag,
)

MESSAGE_MAX_CHARS = 500
SESSION_ID_PATTERN = r"^[A-Za-z0-9_-]{8,64}$"
CREDENTIAL_MAX_CHARS = 256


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
    message_id: str  # rate this reply with POST /feedback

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
            message_id=response.message_id,
        )


# ------------------------------------------------------------------ FAQs


class FaqIn(ApiModel):
    """A FAQ as sent by the admin panel (create or full update)."""

    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=QUESTION_MAX_LENGTH)
    ]
    answer: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=5, max_length=ANSWER_MAX_LENGTH)
    ]
    category: FaqCategory
    tags: list[Tag] = Field(default_factory=list, max_length=TAGS_MAX_COUNT)

    def to_draft(self) -> FaqDraft:
        """Map to the domain model (duplicate tags removed, order kept)."""
        return FaqDraft(
            question=self.question,
            answer=self.answer,
            category=self.category,
            tags=tuple(dict.fromkeys(self.tags)),
        )


class FaqOut(ApiModel):
    """A stored FAQ."""

    id: int
    question: str
    answer: str
    category: FaqCategory
    tags: list[str]

    @classmethod
    def from_domain(cls, faq: Faq) -> Self:
        """Map a domain FAQ to the public shape."""
        return cls(
            id=faq.id,
            question=faq.question,
            answer=faq.answer,
            category=faq.category,
            tags=list(faq.tags),
        )


# ------------------------------------------------------------------ auth


class LoginRequest(ApiModel):
    """Admin credentials. Length-capped so a huge body can't stall the hasher."""

    username: Annotated[str, StringConstraints(min_length=1, max_length=CREDENTIAL_MAX_CHARS)]
    password: Annotated[str, StringConstraints(min_length=1, max_length=CREDENTIAL_MAX_CHARS)]


class SessionOut(ApiModel):
    """Who is signed in."""

    username: str
    role: Literal["admin"]


# ------------------------------------------------------------------ feedback

MESSAGE_ID_PATTERN = r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"


class FeedbackIn(ApiModel):
    """A thumbs up (helpful) or down on one reply."""

    message_id: Annotated[str, StringConstraints(pattern=MESSAGE_ID_PATTERN)]
    helpful: bool


class FaqFeedbackOut(ApiModel):
    """Ratings for answers based on one FAQ."""

    faq_id: int
    question: str | None  # None if the FAQ was deleted since
    helpful: int
    unhelpful: int


class FeedbackSummaryOut(ApiModel):
    """Answer ratings at a glance, for the admin panel."""

    total: int
    helpful: int
    helpful_rate: float | None
    most_unhelpful: list[FaqFeedbackOut]

    @classmethod
    def from_domain(cls, summary: FeedbackSummary, questions: dict[int, str]) -> Self:
        """Map the domain summary, adding each FAQ's current question."""
        return cls(
            total=summary.total,
            helpful=summary.helpful,
            helpful_rate=summary.helpful_rate,
            most_unhelpful=[
                FaqFeedbackOut(
                    faq_id=item.faq_id,
                    question=questions.get(item.faq_id),
                    helpful=item.helpful,
                    unhelpful=item.unhelpful,
                )
                for item in summary.most_unhelpful
            ],
        )
