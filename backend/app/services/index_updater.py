"""Keeps the search index in step with the FAQ database (an Observer)."""

import asyncio
import time

from app.core.logging import get_logger
from app.domain.interfaces import Indexable
from app.services.events import FaqsChanged

logger = get_logger(__name__)


class IndexUpdater:
    """Rebuilds the index whenever FAQs change.

    Rebuilds run in a worker thread (embedding is CPU work) and one at a time:
    the lock is first-in-first-out, so the last edit is always indexed last.
    Chat requests keep using the previous index until the new one is swapped in.
    """

    def __init__(self, index: Indexable) -> None:
        self._index = index
        self._lock = asyncio.Lock()

    async def __call__(self, event: FaqsChanged) -> None:
        """Event handler: rebuild from the current FAQ set."""
        async with self._lock:
            started = time.perf_counter()
            await asyncio.to_thread(self._index.rebuild, event.faqs)
            logger.info(
                "index_rebuilt",
                reason=event.action,
                faq_id=event.faq_id,
                index_size=self._index.size,
                index_version=self._index.version,
                rebuild_ms=round((time.perf_counter() - started) * 1000, 1),
            )
