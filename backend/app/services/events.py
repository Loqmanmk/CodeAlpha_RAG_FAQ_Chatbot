"""In-process events (Observer pattern).

Publishers don't know who listens: ``FaqAdminService`` announces that FAQs
changed, and the search index (or, later, anything else) reacts. Adding a
listener never touches the publisher (Open/Closed).
"""

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from app.core.logging import get_logger
from app.domain.models import Faq

logger = get_logger(__name__)

type Handler[E] = Callable[[E], Awaitable[None]]


@dataclass(frozen=True, slots=True)
class FaqsChanged:
    """The knowledge base changed; ``faqs`` is the complete, current set."""

    action: Literal["created", "updated", "deleted"]
    faq_id: int
    faqs: Sequence[Faq]


class EventBus[E]:
    """Delivers each event to every subscriber, in subscription order."""

    def __init__(self) -> None:
        self._handlers: list[Handler[E]] = []

    def subscribe(self, handler: Handler[E]) -> Callable[[], None]:
        """Register ``handler``; returns a function that unsubscribes it."""
        self._handlers.append(handler)
        return lambda: self._handlers.remove(handler)

    async def emit(self, event: E) -> None:
        """Await every handler. One failing observer never stops the others,
        nor undoes the change that triggered the event: it is logged instead."""
        for handler in list(self._handlers):
            try:
                await handler(event)
            except Exception:
                logger.exception("event_handler_failed", event_type=type(event).__name__)
