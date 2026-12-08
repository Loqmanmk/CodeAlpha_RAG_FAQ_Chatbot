"""Conversation memory: follow-up detection, contextual retrieval and session storage."""

import pytest

from app.core.exceptions import CacheError
from app.domain.models import ConversationTurn, RetrievedFaq
from app.services.conversation import (
    ConversationMemory,
    contextualize,
    is_follow_up,
    retrieve_in_context,
)
from tests.fakes import DictCache, make_faq, retrieved

GIFT = ConversationTurn(
    question="I want to buy a gift card", answer="Gift cards are valid 2 years."
)
OLD = make_faq(1, "Old topic?")
NEW = make_faq(2, "New topic?")


@pytest.mark.parametrize(
    ("message", "expected"),
    [
        ("how long is it valid?", True),  # refers back
        ("is there a minimum for that?", True),
        ("and for express?", True),  # continues
        ("what about cancelling?", True),
        ("I forgot my password", False),  # self-contained
        ("do you have a student discount?", False),
        ("", False),
        (" ".join(["it"] + ["word"] * 15), False),  # long messages carry their own context
    ],
)
def test_is_follow_up(message: str, expected: bool) -> None:
    assert is_follow_up(message) is expected


def test_contextualize_completes_follow_ups_only() -> None:
    assert contextualize("how long is it valid?", [GIFT]) == (
        "I want to buy a gift card how long is it valid?"
    )
    assert contextualize("I forgot my password", [GIFT]) == "I forgot my password"
    assert contextualize("how long is it valid?", []) == "how long is it valid?"


class ScriptedRetriever:
    def __init__(self, script: dict[str, list[RetrievedFaq]]) -> None:
        self.script = script
        self.queries: list[str] = []

    @property
    def name(self) -> str:
        return "scripted"

    def retrieve(self, query: str, k: int) -> list[RetrievedFaq]:
        self.queries.append(query)
        return self.script.get(query, [])[:k]


FOLLOW = "how long is it valid?"
WITH_CONTEXT = f"{GIFT.question} {FOLLOW}"


def test_context_wins_when_clearly_more_confident() -> None:
    retriever = ScriptedRetriever(
        {FOLLOW: [retrieved(OLD, 0.3)], WITH_CONTEXT: [retrieved(NEW, 0.8)]}
    )
    results, used = retrieve_in_context(retriever, FOLLOW, [GIFT], k=3, margin=0.1)
    assert (results[0].faq.id, used) == (2, True)


def test_message_alone_wins_unless_context_beats_it_by_the_margin() -> None:
    retriever = ScriptedRetriever(
        {FOLLOW: [retrieved(OLD, 0.75)], WITH_CONTEXT: [retrieved(NEW, 0.8)]}
    )
    results, used = retrieve_in_context(retriever, FOLLOW, [GIFT], k=3, margin=0.1)
    assert (results[0].faq.id, used) == (1, False)


def test_context_used_when_message_alone_finds_nothing() -> None:
    retriever = ScriptedRetriever({WITH_CONTEXT: [retrieved(NEW, 0.5)]})
    results, used = retrieve_in_context(retriever, FOLLOW, [GIFT], k=3, margin=0.1)
    assert (results[0].faq.id, used) == (2, True)


def test_no_second_search_for_standalone_messages() -> None:
    retriever = ScriptedRetriever({"I forgot my password": [retrieved(NEW, 0.9)]})
    _, used = retrieve_in_context(retriever, "I forgot my password", [GIFT], k=3, margin=0.1)
    assert used is False
    assert retriever.queries == ["I forgot my password"]


# ------------------------------------------------------------------ memory store


async def test_memory_keeps_the_last_turns_per_session() -> None:
    memory = ConversationMemory(DictCache(), max_turns=2, ttl_seconds=60)
    for i in range(3):
        await memory.remember("s1", ConversationTurn(question=f"q{i}", answer=f"a{i}"))
    await memory.remember("s2", GIFT)

    assert [t.question for t in await memory.recent("s1")] == ["q1", "q2"]
    assert await memory.recent("s2") == (GIFT,)
    assert await memory.recent("unknown") == ()


async def test_memory_refreshes_expiry_and_truncates_long_text() -> None:
    store = DictCache()
    memory = ConversationMemory(store, max_turns=3, ttl_seconds=900)
    await memory.remember("s1", ConversationTurn(question="q" * 2000, answer="a" * 2000))
    (turn,) = await memory.recent("s1")
    assert len(turn.question) == len(turn.answer) == 500
    assert store.writes[-1][1] == 900


async def test_memory_disabled_or_without_session() -> None:
    store = DictCache()
    off = ConversationMemory(store, max_turns=0, ttl_seconds=60)
    await off.remember("s1", GIFT)
    assert off.enabled is False
    assert await off.recent("s1") == ()

    on = ConversationMemory(store, max_turns=3, ttl_seconds=60)
    await on.remember(None, GIFT)
    assert await on.recent(None) == ()
    assert store.writes == []


class BrokenStore:
    async def get(self, key: str) -> str | None:
        raise CacheError("down")

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        raise CacheError("down")


async def test_broken_or_corrupt_store_means_no_memory_not_an_error() -> None:
    broken = ConversationMemory(BrokenStore(), max_turns=3, ttl_seconds=60)
    await broken.remember("s1", GIFT)  # does not raise
    assert await broken.recent("s1") == ()

    store = DictCache()
    store.data["conv:v1:s1"] = "{not json"
    assert await ConversationMemory(store, max_turns=3, ttl_seconds=60).recent("s1") == ()
