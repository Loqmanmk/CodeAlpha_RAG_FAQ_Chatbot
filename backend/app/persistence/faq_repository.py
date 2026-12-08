"""FAQ storage in SQLite (Repository pattern).

Services only see domain ``Faq`` objects; SQL and table rows stay here, so
moving to PostgreSQL would change this file and the engine URL only.
"""

from collections.abc import Sequence

from sqlalchemy import Engine, func, or_
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.core.exceptions import DuplicateQuestionError, NotFoundError
from app.domain.models import Faq, FaqCategory, FaqDraft
from app.persistence.db import TAG_SEPARATOR, FaqRecord, utc_now

SEARCH_MAX_CHARS = 100
_LIKE_ESCAPE = "\\"


def _question_key(question: str) -> str:
    return " ".join(question.casefold().split())


def _like_pattern(text: str) -> str:
    """Contains-pattern where the user's % and _ are matched literally."""
    escaped = (
        text.replace(_LIKE_ESCAPE, _LIKE_ESCAPE * 2)
        .replace("%", f"{_LIKE_ESCAPE}%")
        .replace("_", f"{_LIKE_ESCAPE}_")
    )
    return f"%{escaped}%"


def _to_domain(record: FaqRecord) -> Faq:
    assert record.id is not None  # noqa: S101 - rows read from the DB always have an id
    return Faq(
        id=record.id,
        question=record.question,
        answer=record.answer,
        category=FaqCategory(record.category),
        tags=tuple(tag for tag in record.tags.split(TAG_SEPARATOR) if tag),
    )


def _new_record(draft: FaqDraft, faq_id: int | None = None) -> FaqRecord:
    return FaqRecord(
        id=faq_id,
        question=draft.question,
        question_key=_question_key(draft.question),
        answer=draft.answer,
        category=draft.category.value,
        tags=TAG_SEPARATOR.join(draft.tags),
    )


class SqlFaqRepository:
    """Implements ``FaqRepository`` on SQLModel. Blocking: call from a worker thread."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def search(self, query: str | None = None, category: FaqCategory | None = None) -> list[Faq]:
        """Case-insensitive search in question, answer and tags (bound parameters only)."""
        statement = select(FaqRecord).order_by(col(FaqRecord.id))
        if category is not None:
            statement = statement.where(FaqRecord.category == category.value)
        text = (query or "").strip()[:SEARCH_MAX_CHARS].casefold()
        if text:
            pattern = _like_pattern(text)
            statement = statement.where(
                or_(
                    func.lower(FaqRecord.question).like(pattern, escape=_LIKE_ESCAPE),
                    func.lower(FaqRecord.answer).like(pattern, escape=_LIKE_ESCAPE),
                    func.lower(FaqRecord.tags).like(pattern, escape=_LIKE_ESCAPE),
                )
            )
        with Session(self._engine) as session:
            return [_to_domain(record) for record in session.exec(statement)]

    def get(self, faq_id: int) -> Faq:
        """One FAQ by id."""
        with Session(self._engine) as session:
            return _to_domain(self._require(session, faq_id))

    def create(self, draft: FaqDraft) -> Faq:
        """Insert a FAQ and return it with its new id."""
        with Session(self._engine) as session:
            return self._commit(session, _new_record(draft))

    def update(self, faq_id: int, draft: FaqDraft) -> Faq:
        """Replace the content of an existing FAQ."""
        with Session(self._engine) as session:
            record = self._require(session, faq_id)
            fresh = _new_record(draft)
            record.question, record.question_key = fresh.question, fresh.question_key
            record.answer, record.category, record.tags = fresh.answer, fresh.category, fresh.tags
            record.updated_at = utc_now()
            return self._commit(session, record)

    def delete(self, faq_id: int) -> None:
        """Remove a FAQ."""
        with Session(self._engine) as session:
            session.delete(self._require(session, faq_id))
            session.commit()

    def count(self) -> int:
        """Number of stored FAQs."""
        with Session(self._engine) as session:
            return session.exec(select(func.count()).select_from(FaqRecord)).one()

    def seed(self, faqs: Sequence[Faq]) -> int:
        """First start only: copy the curated JSON dataset into the database."""
        with Session(self._engine) as session:
            if session.exec(select(func.count()).select_from(FaqRecord)).one() > 0:
                return 0
            session.add_all(_new_record(faq.draft(), faq_id=faq.id) for faq in faqs)
            session.commit()
        return len(faqs)

    @staticmethod
    def _require(session: Session, faq_id: int) -> FaqRecord:
        record = session.get(FaqRecord, faq_id)
        if record is None:
            raise NotFoundError
        return record

    @staticmethod
    def _commit(session: Session, record: FaqRecord) -> Faq:
        session.add(record)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise DuplicateQuestionError from exc
        session.refresh(record)
        return _to_domain(record)
