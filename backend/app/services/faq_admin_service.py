"""The FAQ management use case: list, create, edit and delete FAQs."""

import asyncio
from typing import Literal

from app.core.logging import get_logger
from app.domain.interfaces import FaqRepository
from app.domain.models import Faq, FaqCategory, FaqDraft
from app.services.events import EventBus, FaqsChanged

logger = get_logger(__name__)


class FaqAdminService:
    """Changes the knowledge base and announces every change.

    It does not know about the search index: it publishes ``FaqsChanged`` and
    the index subscribes (Observer). Repository calls are blocking SQLite I/O,
    so they run in worker threads.
    """

    def __init__(self, repository: FaqRepository, events: EventBus[FaqsChanged]) -> None:
        self._repository = repository
        self._events = events

    async def search(
        self, query: str | None = None, category: FaqCategory | None = None
    ) -> list[Faq]:
        """FAQs matching the filters, ordered by id."""
        return await asyncio.to_thread(self._repository.search, query, category)

    async def get(self, faq_id: int) -> Faq:
        """One FAQ (404 if missing)."""
        return await asyncio.to_thread(self._repository.get, faq_id)

    async def create(self, draft: FaqDraft) -> Faq:
        """Add a FAQ; the assistant can answer with it as soon as this returns."""
        faq = await asyncio.to_thread(self._repository.create, draft)
        await self._changed("created", faq.id)
        return faq

    async def update(self, faq_id: int, draft: FaqDraft) -> Faq:
        """Edit a FAQ; the index is rebuilt before this returns."""
        faq = await asyncio.to_thread(self._repository.update, faq_id, draft)
        await self._changed("updated", faq.id)
        return faq

    async def delete(self, faq_id: int) -> None:
        """Remove a FAQ; it disappears from answers before this returns."""
        await asyncio.to_thread(self._repository.delete, faq_id)
        await self._changed("deleted", faq_id)

    async def _changed(self, action: Literal["created", "updated", "deleted"], faq_id: int) -> None:
        # Audit trail: who did what is in the request log (request id); never the FAQ text.
        logger.info("faq_changed", action=action, faq_id=faq_id)
        faqs = await asyncio.to_thread(self._repository.search)
        await self._events.emit(FaqsChanged(action=action, faq_id=faq_id, faqs=faqs))
