"""Observer wiring: FaqAdminService publishes, IndexUpdater rebuilds the index."""

import asyncio
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.core.exceptions import NotFoundError
from app.domain.models import Faq, FaqCategory, FaqDraft
from app.persistence.db import create_db_engine
from app.persistence.faq_repository import SqlFaqRepository
from app.services.events import EventBus, FaqsChanged
from app.services.faq_admin_service import FaqAdminService
from app.services.index_updater import IndexUpdater
from tests.fakes import FakeRetriever

SEED = [
    Faq(
        id=1,
        question="How do I track my order?",
        answer="Go to My Account.",
        category=FaqCategory.ORDERS,
    ),
]
NEW = FaqDraft(
    question="Can I pay with PayPal?",
    answer="Yes, PayPal works.",
    category=FaqCategory.PAYMENTS,
    tags=("paypal",),
)


# ------------------------------------------------------------------ event bus


async def test_bus_delivers_in_subscription_order() -> None:
    bus: EventBus[str] = EventBus()
    seen: list[str] = []

    async def first(event: str) -> None:
        seen.append(f"first:{event}")

    async def second(event: str) -> None:
        seen.append(f"second:{event}")

    bus.subscribe(first)
    bus.subscribe(second)
    await bus.emit("x")
    assert seen == ["first:x", "second:x"]


async def test_failing_handler_does_not_stop_the_others() -> None:
    bus: EventBus[str] = EventBus()
    seen: list[str] = []

    async def broken(_: str) -> None:
        raise RuntimeError("boom")

    async def healthy(event: str) -> None:
        seen.append(event)

    bus.subscribe(broken)
    bus.subscribe(healthy)
    await bus.emit("x")  # does not raise
    assert seen == ["x"]


async def test_unsubscribe() -> None:
    bus: EventBus[str] = EventBus()
    seen: list[str] = []

    async def handler(event: str) -> None:
        seen.append(event)

    unsubscribe = bus.subscribe(handler)
    unsubscribe()
    await bus.emit("x")
    assert seen == []


# ------------------------------------------------------------------ admin service


@pytest.fixture
def repo(tmp_path: Path) -> Iterator[SqlFaqRepository]:
    engine = create_db_engine(f"sqlite:///{tmp_path / 'admin.db'}")
    repository = SqlFaqRepository(engine)
    repository.seed(SEED)
    yield repository
    engine.dispose()


@pytest.fixture
def events() -> list[FaqsChanged]:
    return []


@pytest.fixture
def service(repo: SqlFaqRepository, events: list[FaqsChanged]) -> FaqAdminService:
    bus: EventBus[FaqsChanged] = EventBus()

    async def record(event: FaqsChanged) -> None:
        events.append(event)

    bus.subscribe(record)
    return FaqAdminService(repo, bus)


async def test_create_publishes_the_full_current_set(
    service: FaqAdminService, events: list[FaqsChanged]
) -> None:
    created = await service.create(NEW)
    (event,) = events
    assert event.action == "created"
    assert event.faq_id == created.id
    assert [faq.id for faq in event.faqs] == [1, created.id]


async def test_update_and_delete_publish(
    service: FaqAdminService, events: list[FaqsChanged]
) -> None:
    await service.update(1, NEW)
    await service.delete(1)
    assert [(e.action, e.faq_id) for e in events] == [("updated", 1), ("deleted", 1)]
    assert events[-1].faqs == []


async def test_failed_write_publishes_nothing(
    service: FaqAdminService, events: list[FaqsChanged]
) -> None:
    with pytest.raises(NotFoundError):
        await service.update(999, NEW)
    assert events == []


async def test_reads_do_not_publish(service: FaqAdminService, events: list[FaqsChanged]) -> None:
    assert (await service.get(1)).id == 1
    assert len(await service.search("track")) == 1
    assert events == []


# ------------------------------------------------------------------ index updater


async def test_updater_rebuilds_the_index_with_the_new_set() -> None:
    index = FakeRetriever()
    faqs = [*SEED]
    await IndexUpdater(index)(FaqsChanged(action="created", faq_id=1, faqs=faqs))
    assert index.rebuilt_with == [faqs]


async def test_updater_applies_rebuilds_one_at_a_time_in_order() -> None:
    index = FakeRetriever()
    updater = IndexUpdater(index)
    first, second = [SEED[0]], []
    await asyncio.gather(
        updater(FaqsChanged(action="created", faq_id=1, faqs=first)),
        updater(FaqsChanged(action="deleted", faq_id=1, faqs=second)),
    )
    # The last change is indexed last, so the index ends in the latest state.
    assert index.rebuilt_with == [first, second]
