"""Answer feedback: users rate replies; admins see which answers don't help."""

import asyncio
from typing import Final

from pydantic import ValidationError

from app.core.exceptions import CacheError, NotFoundError, ReplyExpiredError
from app.core.logging import get_logger
from app.domain.interfaces import Cache, FaqRepository, FeedbackRepository
from app.domain.models import ChatResponse, FeedbackSummary, ReplyRecord

logger = get_logger(__name__)

KEY_PREFIX: Final = "reply:v1"


class ReplyLog:
    """Remembers what each reply was (FAQ, mode, confidence) for a limited time.

    Feedback only carries a message id; this log says what the vote is about.
    Only ids of replies this server actually gave can be rated, so anyone
    posting random ids can't pollute the analytics. No user text is kept.
    """

    def __init__(self, store: Cache, ttl_seconds: int) -> None:
        self._store = store
        self._ttl = ttl_seconds

    async def remember(self, response: ChatResponse) -> None:
        """Record a delivered reply under its message id."""
        record = ReplyRecord(
            faq_id=response.sources[0].faq.id if response.sources else None,
            mode=response.mode,
            confidence=response.confidence,
            is_fallback=response.is_fallback,
        )
        try:
            await self._store.set(
                self._key(response.message_id), record.model_dump_json(), self._ttl
            )
        except CacheError as exc:
            logger.warning("reply_log_write_failed", error_type=type(exc).__name__)

    async def find(self, message_id: str) -> ReplyRecord | None:
        """The reply behind a message id, or None if unknown or expired."""
        try:
            raw = await self._store.get(self._key(message_id))
            return ReplyRecord.model_validate_json(raw) if raw else None
        except (CacheError, ValidationError) as exc:
            logger.warning("reply_log_read_failed", error_type=type(exc).__name__)
            return None

    @staticmethod
    def _key(message_id: str) -> str:
        return f"{KEY_PREFIX}:{message_id}"


class FeedbackService:
    """Records ratings and summarizes them, with FAQ questions for readability."""

    def __init__(
        self, repository: FeedbackRepository, replies: ReplyLog, faqs: FaqRepository
    ) -> None:
        self._repository = repository
        self._replies = replies
        self._faqs = faqs

    async def rate(self, message_id: str, helpful: bool) -> None:
        """Store a vote for a recent reply (voting again changes the vote)."""
        reply = await self._replies.find(message_id)
        if reply is None:
            raise ReplyExpiredError
        await asyncio.to_thread(self._repository.save, message_id, helpful, reply)
        logger.info(
            "feedback_recorded",
            helpful=helpful,
            faq_id=reply.faq_id,
            mode=reply.mode,
            is_fallback=reply.is_fallback,
        )

    async def summary(self, limit: int) -> tuple[FeedbackSummary, dict[int, str]]:
        """Totals plus the most unhelpful FAQs, with their current questions."""
        summary = await asyncio.to_thread(self._repository.summary, limit)
        questions: dict[int, str] = {}
        for item in summary.most_unhelpful:
            try:
                faq = await asyncio.to_thread(self._faqs.get, item.faq_id)
                questions[item.faq_id] = faq.question
            except NotFoundError:
                continue  # rated, then deleted by an admin: shown without its question
        return summary, questions
