"""Answer ratings in SQLite (Repository pattern)."""

from sqlalchemy import Engine, case, func
from sqlmodel import Session, col, select

from app.domain.models import FaqFeedbackCount, FeedbackSummary, ReplyRecord
from app.persistence.db import FeedbackRecord, utc_now


class SqlFeedbackRepository:
    """Implements ``FeedbackRepository``. Blocking: call from a worker thread."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def save(self, message_id: str, helpful: bool, reply: ReplyRecord) -> None:
        """Insert, or update the vote if this reply was already rated."""
        with Session(self._engine) as session:
            record = session.exec(
                select(FeedbackRecord).where(FeedbackRecord.message_id == message_id)
            ).first()
            if record is None:
                record = FeedbackRecord(
                    message_id=message_id,
                    helpful=helpful,
                    faq_id=reply.faq_id,
                    mode=reply.mode,
                    confidence=reply.confidence,
                    is_fallback=reply.is_fallback,
                )
            else:
                record.helpful = helpful
                record.updated_at = utc_now()
            session.add(record)
            session.commit()

    def summary(self, limit: int) -> FeedbackSummary:
        """Overall counts and the FAQs with the most unhelpful votes."""
        with Session(self._engine) as session:
            total = session.exec(select(func.count()).select_from(FeedbackRecord)).one()
            helpful = session.exec(
                select(func.count())
                .select_from(FeedbackRecord)
                .where(col(FeedbackRecord.helpful).is_(True))
            ).one()
            is_helpful = col(FeedbackRecord.helpful).is_(True)
            up = func.sum(case((is_helpful, 1), else_=0))
            unhelpful = func.sum(case((is_helpful, 0), else_=1))
            rows = session.exec(
                select(col(FeedbackRecord.faq_id), up, unhelpful)
                .where(col(FeedbackRecord.faq_id).is_not(None))
                .group_by(col(FeedbackRecord.faq_id))
                .having(unhelpful > 0)
                .order_by(unhelpful.desc(), col(FeedbackRecord.faq_id))
                .limit(limit)
            ).all()
        return FeedbackSummary(
            total=total,
            helpful=helpful,
            most_unhelpful=tuple(
                FaqFeedbackCount(faq_id=faq_id, helpful=int(up or 0), unhelpful=int(down or 0))
                for faq_id, up, down in rows
                if faq_id is not None
            ),
        )
