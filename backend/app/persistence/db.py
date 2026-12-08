"""SQLite engine and table definitions (SQLModel)."""

from datetime import UTC, datetime

from sqlalchemy import Engine, event
from sqlmodel import Field, SQLModel, create_engine

from app.domain.models import ANSWER_MAX_LENGTH, QUESTION_MAX_LENGTH

TAG_SEPARATOR = ","


def utc_now() -> datetime:
    """Timezone-aware 'now', for audit columns."""
    return datetime.now(UTC)


class FaqRecord(SQLModel, table=True):
    """Database row for a FAQ. Mapped to/from the domain ``Faq`` by the repository."""

    __tablename__ = "faqs"

    id: int | None = Field(default=None, primary_key=True)
    question: str = Field(max_length=QUESTION_MAX_LENGTH)
    # Lower-cased copy with a unique index: no two FAQs can ask the same question.
    question_key: str = Field(max_length=QUESTION_MAX_LENGTH, unique=True, index=True)
    answer: str = Field(max_length=ANSWER_MAX_LENGTH)
    category: str = Field(index=True, max_length=32)
    tags: str = ""  # comma-separated, already validated and normalized
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class FeedbackRecord(SQLModel, table=True):
    """A thumbs up/down on one reply. Stores what was answered, never the user's text."""

    __tablename__ = "feedback"

    id: int | None = Field(default=None, primary_key=True)
    message_id: str = Field(max_length=64, unique=True, index=True)
    helpful: bool = Field(index=True)
    faq_id: int | None = Field(default=None, index=True)  # top source; None for fallbacks
    mode: str = Field(max_length=16)
    confidence: float
    is_fallback: bool
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


def create_db_engine(url: str) -> Engine:
    """Create the engine and the tables if they do not exist yet."""
    engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(connection: object, _record: object) -> None:
        # WAL lets readers work while an admin writes; foreign keys for future tables.
        cursor = connection.cursor()  # type: ignore[attr-defined]
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    SQLModel.metadata.create_all(engine)
    return engine
