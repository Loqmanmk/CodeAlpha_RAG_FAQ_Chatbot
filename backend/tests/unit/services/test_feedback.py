"""Reply log, feedback service and the SQLite feedback repository."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from app.core.exceptions import CacheError, ReplyExpiredError
from app.domain.models import ChatResponse, ReplyRecord
from app.persistence.db import create_db_engine
from app.persistence.faq_repository import SqlFaqRepository
from app.persistence.feedback_repository import SqlFeedbackRepository
from app.services.feedback_service import FeedbackService, ReplyLog
from tests.fakes import DictCache, make_faq, retrieved

ANSWER = make_faq(7, "How do I return an item?")


def response(message_id: str, sources: bool = True) -> ChatResponse:
    return ChatResponse(
        answer="Go to My Account.",
        confidence=0.8,
        sources=(retrieved(ANSWER, 0.8),) if sources else (),
        suggestions=(),
        is_fallback=not sources,
        mode="extractive",
        message_id=message_id,
    )


def reply(faq_id: int | None) -> ReplyRecord:
    return ReplyRecord(faq_id=faq_id, mode="rag", confidence=0.7, is_fallback=faq_id is None)


# ------------------------------------------------------------------ reply log


async def test_reply_log_remembers_what_was_answered() -> None:
    store = DictCache()
    log = ReplyLog(store, ttl_seconds=3600)
    await log.remember(response("m1"))
    await log.remember(response("m2", sources=False))

    assert await log.find("m1") == ReplyRecord(
        faq_id=7, mode="extractive", confidence=0.8, is_fallback=False
    )
    assert (await log.find("m2")).faq_id is None  # type: ignore[union-attr]
    assert await log.find("never-issued") is None
    assert store.writes[0][1] == 3600
    assert "Go to My Account" not in store.data["reply:v1:m1"]  # no answer or user text kept


class BrokenStore:
    async def get(self, key: str) -> str | None:
        raise CacheError("down")

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        raise CacheError("down")


async def test_reply_log_survives_a_broken_store() -> None:
    log = ReplyLog(BrokenStore(), ttl_seconds=60)
    await log.remember(response("m1"))
    assert await log.find("m1") is None


# ------------------------------------------------------------------ SQLite repository


@pytest.fixture
def engine_path(tmp_path: Path) -> Path:
    return tmp_path / "feedback.db"


@pytest.fixture
def repos(engine_path: Path) -> Iterator[tuple[SqlFeedbackRepository, SqlFaqRepository]]:
    engine = create_db_engine(f"sqlite:///{engine_path}")
    faqs = SqlFaqRepository(engine)
    faqs.seed([ANSWER, make_faq(8, "Where is my order?")])
    yield SqlFeedbackRepository(engine), faqs
    engine.dispose()


def test_summary_counts_and_ranks_unhelpful_faqs(
    repos: tuple[SqlFeedbackRepository, SqlFaqRepository],
) -> None:
    feedback, _ = repos
    feedback.save("a", helpful=False, reply=reply(7))
    feedback.save("b", helpful=False, reply=reply(7))
    feedback.save("c", helpful=True, reply=reply(7))
    feedback.save("d", helpful=False, reply=reply(8))
    feedback.save("e", helpful=True, reply=reply(None))  # fallback: no FAQ
    feedback.save("f", helpful=True, reply=reply(9))  # never unhelpful: not listed

    summary = feedback.summary(limit=5)

    assert (summary.total, summary.helpful) == (6, 3)
    assert summary.helpful_rate == 0.5
    assert [(i.faq_id, i.helpful, i.unhelpful) for i in summary.most_unhelpful] == [
        (7, 1, 2),
        (8, 0, 1),
    ]
    assert len(feedback.summary(limit=1).most_unhelpful) == 1


def test_voting_again_changes_the_vote(
    repos: tuple[SqlFeedbackRepository, SqlFaqRepository],
) -> None:
    feedback, _ = repos
    feedback.save("a", helpful=False, reply=reply(7))
    feedback.save("a", helpful=True, reply=reply(7))
    summary = feedback.summary(limit=5)
    assert (summary.total, summary.helpful) == (1, 1)


def test_empty_summary(repos: tuple[SqlFeedbackRepository, SqlFaqRepository]) -> None:
    summary = repos[0].summary(limit=5)
    assert (summary.total, summary.helpful_rate, summary.most_unhelpful) == (0, None, ())


# ------------------------------------------------------------------ service


async def test_service_rates_known_replies_only(
    repos: tuple[SqlFeedbackRepository, SqlFaqRepository],
) -> None:
    feedback, faqs = repos
    log = ReplyLog(DictCache(), ttl_seconds=60)
    service = FeedbackService(feedback, log, faqs)
    await log.remember(response("m1"))

    await service.rate("m1", helpful=False)
    with pytest.raises(ReplyExpiredError):
        await service.rate("unknown", helpful=True)

    summary, questions = await service.summary(limit=5)
    assert summary.total == 1
    assert questions == {7: "How do I return an item?"}


async def test_summary_skips_questions_of_deleted_faqs(
    repos: tuple[SqlFeedbackRepository, SqlFaqRepository],
) -> None:
    feedback, faqs = repos
    feedback.save("a", helpful=False, reply=reply(7))
    faqs.delete(7)
    summary, questions = await FeedbackService(feedback, ReplyLog(DictCache(), 60), faqs).summary(5)
    assert summary.most_unhelpful[0].faq_id == 7
    assert questions == {}
