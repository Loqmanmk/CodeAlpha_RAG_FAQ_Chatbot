"""Core entities shared by every layer."""

from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StringConstraints

QUESTION_MAX_LENGTH = 300
ANSWER_MAX_LENGTH = 2000
TAG_MAX_LENGTH = 30
TAGS_MAX_COUNT = 10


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


class Faq(BaseModel):
    """One question-and-answer pair from the knowledge base."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    id: int = Field(gt=0)
    question: str = Field(min_length=5, max_length=QUESTION_MAX_LENGTH)
    answer: str = Field(min_length=5, max_length=ANSWER_MAX_LENGTH)
    category: FaqCategory
    tags: tuple[Tag, ...] = Field(default=(), max_length=TAGS_MAX_COUNT)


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
    """The text shown to the user and how it was produced."""

    model_config = ConfigDict(frozen=True)

    text: str
    mode: AnswerMode


class ChatResponse(BaseModel):
    """Everything the chat UI needs to render one bot reply."""

    model_config = ConfigDict(frozen=True)

    answer: str
    confidence: float = Field(ge=0.0, le=1.0)
    sources: tuple[RetrievedFaq, ...]
    suggestions: tuple[str, ...]
    is_fallback: bool
    mode: AnswerMode
