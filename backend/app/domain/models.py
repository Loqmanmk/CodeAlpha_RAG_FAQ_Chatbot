"""Core entities shared by every layer."""

import hashlib
from collections.abc import Sequence
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints

QUESTION_MAX_LENGTH = 300
ANSWER_MAX_LENGTH = 2000
TAG_MAX_LENGTH = 30
TAGS_MAX_COUNT = 10
FINGERPRINT_CHARS = 16


def _normalize_tag(value: object) -> object:
    """Trim and lowercase before the pattern check, so " Tracking " is accepted."""
    return value.strip().lower() if isinstance(value, str) else value


Tag = Annotated[
    str,
    BeforeValidator(_normalize_tag),
    StringConstraints(
        min_length=2,
        max_length=TAG_MAX_LENGTH,
        pattern=r"^[a-z0-9][a-z0-9-]*$",
    ),
]


class FaqCategory(StrEnum):
    """Allow-list of FAQ categories, so bad data is rejected at the edge."""

    ORDERS = "orders"
    SHIPPING = "shipping"
    RETURNS = "returns"
    PAYMENTS = "payments"
    ACCOUNT = "account"
    PRODUCTS = "products"
    PROMOTIONS = "promotions"
    PRIVACY = "privacy"
    SUPPORT = "support"


class FaqDraft(BaseModel):
    """The editable content of a FAQ (what an admin creates or updates)."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)

    question: str = Field(min_length=5, max_length=QUESTION_MAX_LENGTH)
    answer: str = Field(min_length=5, max_length=ANSWER_MAX_LENGTH)
    category: FaqCategory
    tags: tuple[Tag, ...] = Field(default=(), max_length=TAGS_MAX_COUNT)


class Faq(FaqDraft):
    """One stored question-and-answer pair from the knowledge base."""

    id: int = Field(gt=0)

    def draft(self) -> FaqDraft:
        """The editable part, without the id."""
        return FaqDraft.model_validate(self.model_dump(exclude={"id"}))


def faq_fingerprint(faqs: Sequence[Faq]) -> str:
    """Stable content hash of a FAQ set.

    Identical on every instance for identical data, so it can version shared
    caches (Redis) as well as local ones.
    """
    digest = hashlib.sha256()
    for faq in sorted(faqs, key=lambda f: f.id):
        digest.update(faq.model_dump_json().encode())
    return digest.hexdigest()[:FINGERPRINT_CHARS]


AnswerMode = Literal["extractive", "rag"]


class RetrievedFaq(BaseModel):
    """One candidate FAQ with its similarity to the query.

    Every retriever honours the same contract (Liskov): ``score`` is in
    [0, 1], higher is better, and lists come sorted best-first.
    """

    model_config = ConfigDict(frozen=True)

    faq: Faq
    score: float = Field(ge=0.0, le=1.0)
    retriever: str


class GeneratedAnswer(BaseModel):
    """The final text shown to the user and how it was produced."""

    model_config = ConfigDict(frozen=True)

    text: str
    mode: AnswerMode
    # FAQ ids the answer is based on (RAG citations); None = all the sources given.
    cited_faq_ids: tuple[int, ...] | None = None
    # The model judged the FAQs don't answer the question: show suggestions instead.
    declined: bool = False


class AnswerDelta(BaseModel):
    """A piece of an answer while it is being written (streaming)."""

    model_config = ConfigDict(frozen=True)

    text: str


class ChatResponse(BaseModel):
    """Everything the chat UI needs to render one bot reply."""

    model_config = ConfigDict(frozen=True)

    answer: str
    confidence: float = Field(ge=0.0, le=1.0)
    sources: tuple[RetrievedFaq, ...]
    suggestions: tuple[str, ...]
    is_fallback: bool
    mode: AnswerMode
    # Unique per delivered reply (never reused from the cache): what feedback refers to.
    message_id: str = ""


class ConversationTurn(BaseModel):
    """One exchange remembered for follow-up questions."""

    model_config = ConfigDict(frozen=True)

    question: str
    answer: str


class ReplyRecord(BaseModel):
    """What was answered, kept briefly so feedback can be tied to it (no user text)."""

    model_config = ConfigDict(frozen=True)

    faq_id: int | None
    mode: AnswerMode
    confidence: float
    is_fallback: bool


class FaqFeedbackCount(BaseModel):
    """Ratings for answers based on one FAQ."""

    model_config = ConfigDict(frozen=True)

    faq_id: int
    helpful: int
    unhelpful: int


class FeedbackSummary(BaseModel):
    """Aggregated answer ratings for the admin panel."""

    model_config = ConfigDict(frozen=True)

    total: int
    helpful: int
    most_unhelpful: tuple[FaqFeedbackCount, ...]

    @property
    def helpful_rate(self) -> float | None:
        """Share of helpful ratings, or None before any rating."""
        return self.helpful / self.total if self.total else None
