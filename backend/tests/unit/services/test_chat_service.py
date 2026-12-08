"""ChatService orchestration, tested with fakes (no models, no index)."""

import pytest

from app.core.exceptions import CacheError
from app.domain.models import AnswerDelta, GeneratedAnswer
from app.services import chat_service as chat_service_module
from app.services.chat_service import AnswerPolicy, ChatDone, ChatService
from app.services.conversation import ConversationMemory
from app.services.feedback_service import ReplyLog
from app.services.messages import LOW_CONFIDENCE_ANSWER, NO_MATCH_ANSWER
from tests.fakes import DictCache, FakeGenerator, FakeRetriever, make_faq, retrieved

TRACK = make_faq(1, "How do I track my order?")
DELIVERY = make_faq(2, "How long does delivery take?")
RETURNS = make_faq(3, "What is your return policy?")
PAYMENT = make_faq(4, "Which payment methods do you accept?")

POLICY = AnswerPolicy(
    top_k=2,
    confidence_threshold=0.5,
    suggestion_count=3,
    suggestion_min_score=0.2,
)
TTL = 60


def service(
    retriever: FakeRetriever,
    generator: FakeGenerator | None = None,
    cache: DictCache | None = None,
    policy: AnswerPolicy = POLICY,
    ttl: int = TTL,
) -> ChatService:
    return ChatService(retriever, generator or FakeGenerator(), policy, cache or DictCache(), ttl)


# ------------------------------------------------------------------ confident answers


async def test_answers_when_confident() -> None:
    retriever = FakeRetriever(
        [retrieved(TRACK, 0.82), retrieved(DELIVERY, 0.31), retrieved(RETURNS, 0.2)]
    )
    generator = FakeGenerator()
    response = await service(retriever, generator).answer("track order")

    assert response.answer == "generated:1"
    assert response.confidence == 0.82
    assert [s.faq.id for s in response.sources] == [1, 2]  # top_k sources only
    assert response.suggestions == ()
    assert response.is_fallback is False
    assert generator.calls == [("track order", 2)]


async def test_threshold_is_inclusive() -> None:
    response = await service(FakeRetriever([retrieved(TRACK, 0.5)])).answer("q")
    assert response.is_fallback is False


async def test_retrieves_enough_for_sources_and_suggestions() -> None:
    retriever = FakeRetriever([retrieved(TRACK, 0.9)])
    await service(retriever).answer("hello")
    assert retriever.calls == [("hello", 3)]  # max(top_k=2, suggestion_count=3)


# ------------------------------------------------------------------ fallback


async def test_low_confidence_offers_suggestions_instead_of_guessing() -> None:
    retriever = FakeRetriever(
        [
            retrieved(DELIVERY, 0.45),
            retrieved(TRACK, 0.3),
            retrieved(RETURNS, 0.25),
            retrieved(PAYMENT, 0.22),
        ]
    )
    generator = FakeGenerator()
    response = await service(retriever, generator).answer("when does it come")

    assert response.is_fallback is True
    assert response.answer == LOW_CONFIDENCE_ANSWER
    assert response.confidence == 0.45
    assert response.sources == ()
    assert response.suggestions == (DELIVERY.question, TRACK.question, RETURNS.question)
    assert generator.calls == []  # never generate from weak evidence


async def test_weak_suggestions_are_hidden() -> None:
    retriever = FakeRetriever([retrieved(DELIVERY, 0.3), retrieved(TRACK, 0.1)])
    response = await service(retriever).answer("pizza?")
    assert response.suggestions == (DELIVERY.question,)


async def test_no_useful_match_says_so_plainly() -> None:
    retriever = FakeRetriever([retrieved(TRACK, 0.05)])
    response = await service(retriever).answer("asdfgh")
    assert response.answer == NO_MATCH_ANSWER
    assert response.suggestions == ()
    assert response.confidence == 0.05


async def test_no_results_at_all() -> None:
    response = await service(FakeRetriever()).answer("asdfgh")
    assert response.is_fallback is True
    assert response.answer == NO_MATCH_ANSWER
    assert response.confidence == 0.0


async def test_suggestions_can_be_disabled() -> None:
    policy = AnswerPolicy(
        top_k=3, confidence_threshold=0.9, suggestion_count=0, suggestion_min_score=0
    )
    retriever = FakeRetriever([retrieved(TRACK, 0.5)])
    response = await service(retriever, policy=policy).answer("q")
    assert response.suggestions == ()
    assert response.answer == NO_MATCH_ANSWER


# ------------------------------------------------------------------ cache


async def test_second_identical_question_is_served_from_cache() -> None:
    retriever = FakeRetriever([retrieved(TRACK, 0.9)])
    cache = DictCache()
    chat = service(retriever, cache=cache)

    first = await chat.answer("Track my order")
    second = await chat.answer("  track   MY order ")  # same after normalization

    assert first.model_copy(update={"message_id": ""}) == second.model_copy(
        update={"message_id": ""}
    )
    assert first.message_id != second.message_id
    assert len(retriever.calls) == 1
    assert cache.writes[0][1] == TTL


async def test_cache_key_changes_when_faqs_change() -> None:
    retriever = FakeRetriever([retrieved(TRACK, 0.9)])
    chat = service(retriever)
    await chat.answer("track order")
    retriever.rebuild([TRACK, DELIVERY])  # e.g. an admin edited the FAQs
    await chat.answer("track order")
    assert len(retriever.calls) == 2


async def test_cache_disabled_with_zero_ttl() -> None:
    retriever = FakeRetriever([retrieved(TRACK, 0.9)])
    cache = DictCache()
    chat = service(retriever, cache=cache, ttl=0)
    await chat.answer("q")
    await chat.answer("q")
    assert len(retriever.calls) == 2
    assert cache.writes == []


class BrokenCache:
    async def get(self, key: str) -> str | None:
        raise CacheError("down")

    async def set(self, key: str, value: str, ttl_seconds: int) -> None:
        raise CacheError("down")


async def test_broken_cache_never_breaks_the_chat() -> None:
    chat = ChatService(
        FakeRetriever([retrieved(TRACK, 0.9)]), FakeGenerator(), POLICY, BrokenCache(), TTL
    )
    response = await chat.answer("track order")
    assert response.answer == "generated:1"


async def test_corrupt_cache_entry_is_ignored() -> None:
    retriever = FakeRetriever([retrieved(TRACK, 0.9)])
    cache = DictCache()
    chat = service(retriever, cache=cache)
    await chat.answer("q")
    key = next(iter(cache.data))
    cache.data[key] = "{not json"
    response = await chat.answer("q")
    assert response.answer == "generated:1"
    assert len(retriever.calls) == 2


# ------------------------------------------------------------------ logging


class RecordingLogger:
    def __init__(self) -> None:
        self.entries: list[dict[str, object]] = []

    def info(self, event: str, **fields: object) -> None:
        self.entries.append({"event": event, **fields})

    def warning(self, event: str, **fields: object) -> None:
        self.entries.append({"event": event, **fields})


async def test_logs_metadata_but_never_the_message(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = RecordingLogger()
    monkeypatch.setattr(chat_service_module, "logger", recorder)
    private_text = "my card number is 4111 1111"
    await service(FakeRetriever([retrieved(TRACK, 0.9)])).answer(private_text)

    (entry,) = [e for e in recorder.entries if e["event"] == "chat_answered"]
    assert entry["top_score"] == 0.9
    assert entry["top_faq_id"] == 1
    assert entry["cache_hit"] is False
    assert entry["message_chars"] == len(private_text)
    assert "latency_ms" in entry
    assert all(private_text not in str(value) for value in entry.values())


async def test_cache_hits_are_logged_with_the_answered_faq(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorder = RecordingLogger()
    monkeypatch.setattr(chat_service_module, "logger", recorder)
    chat = service(FakeRetriever([retrieved(TRACK, 0.9)]))
    await chat.answer("q")
    await chat.answer("q")
    hit = recorder.entries[-1]
    assert hit["cache_hit"] is True
    assert hit["top_faq_id"] == 1


async def test_cache_failures_are_logged(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = RecordingLogger()
    monkeypatch.setattr(chat_service_module, "logger", recorder)
    chat = ChatService(
        FakeRetriever([retrieved(TRACK, 0.9)]), FakeGenerator(), POLICY, BrokenCache(), TTL
    )
    await chat.answer("q")
    events = [e["event"] for e in recorder.entries]
    assert "cache_read_failed" in events
    assert "cache_write_failed" in events


# ------------------------------------------------------------------ streaming (RAG)


async def test_stream_yields_deltas_then_one_final_reply() -> None:
    generator = FakeGenerator(
        deltas=["It takes ", "3 days."],
        mode="rag",
        result=GeneratedAnswer(text="It takes 3 days.", mode="rag"),
    )
    chat = service(FakeRetriever([retrieved(TRACK, 0.9)]), generator)

    events = [e async for e in chat.stream("when?")]

    *deltas, done = events
    assert [d.text for d in deltas if isinstance(d, AnswerDelta)] == ["It takes ", "3 days."]
    assert isinstance(done, ChatDone)
    assert done.response.answer == "It takes 3 days."
    assert done.response.mode == "rag"
    assert done.cache_hit is False


async def test_cited_faqs_become_the_sources() -> None:
    generator = FakeGenerator(
        mode="rag", result=GeneratedAnswer(text="t", mode="rag", cited_faq_ids=(2,))
    )
    retriever = FakeRetriever([retrieved(TRACK, 0.9), retrieved(DELIVERY, 0.6)])
    response = await service(retriever, generator).answer("q")
    assert [s.faq.id for s in response.sources] == [2]


async def test_unknown_citations_keep_all_sources() -> None:
    generator = FakeGenerator(
        mode="rag", result=GeneratedAnswer(text="t", mode="rag", cited_faq_ids=(99,))
    )
    retriever = FakeRetriever([retrieved(TRACK, 0.9), retrieved(DELIVERY, 0.6)])
    response = await service(retriever, generator).answer("q")
    assert [s.faq.id for s in response.sources] == [1, 2]


async def test_declined_answer_becomes_suggestions() -> None:
    generator = FakeGenerator(
        mode="rag", result=GeneratedAnswer(text="no", mode="rag", declined=True)
    )
    retriever = FakeRetriever([retrieved(TRACK, 0.9), retrieved(DELIVERY, 0.6)])
    response = await service(retriever, generator).answer("q")
    assert response.is_fallback is True
    assert response.answer == LOW_CONFIDENCE_ANSWER
    assert response.suggestions == (TRACK.question, DELIVERY.question)
    assert response.confidence == 0.9


async def test_degraded_answer_is_not_cached() -> None:
    # RAG generator that had to fall back to extractive (provider down).
    generator = FakeGenerator(mode="rag", result=GeneratedAnswer(text="curated", mode="extractive"))
    cache = DictCache()
    retriever = FakeRetriever([retrieved(TRACK, 0.9)])
    chat = service(retriever, generator, cache=cache)
    await chat.answer("q")
    await chat.answer("q")
    assert cache.writes == []
    assert len(retriever.calls) == 2  # the LLM gets another chance next time


async def test_cache_hit_streams_no_deltas() -> None:
    generator = FakeGenerator(
        deltas=["x"], mode="rag", result=GeneratedAnswer(text="x", mode="rag")
    )
    chat = service(FakeRetriever([retrieved(TRACK, 0.9)]), generator)
    await chat.answer("q")
    events = [e async for e in chat.stream("q")]
    assert len(events) == 1
    assert isinstance(events[0], ChatDone)
    assert events[0].cache_hit is True


# ------------------------------------------------------------------ memory + reply ids


def with_memory(
    retriever: FakeRetriever, generator: FakeGenerator | None = None
) -> tuple[ChatService, ConversationMemory, ReplyLog]:
    store = DictCache()
    memory = ConversationMemory(store, max_turns=3, ttl_seconds=60, context_margin=0.1)
    replies = ReplyLog(store, ttl_seconds=60)
    chat = ChatService(
        retriever,
        generator or FakeGenerator(),
        POLICY,
        DictCache(),
        TTL,
        memory=memory,
        replies=replies,
    )
    return chat, memory, replies


async def test_turns_are_remembered_and_passed_to_the_generator() -> None:
    generator = FakeGenerator()
    chat, memory, _ = with_memory(FakeRetriever([retrieved(TRACK, 0.9)]), generator)

    await chat.answer("track my order", session_id="s1")
    await chat.answer("and the delivery?", session_id="s1")

    turns = await memory.recent("s1")
    assert [t.question for t in turns] == ["track my order", "and the delivery?"]
    assert generator.histories[1] == (turns[0],)  # the second answer saw the first turn


async def test_sessions_are_separate_and_optional() -> None:
    generator = FakeGenerator()
    chat, memory, _ = with_memory(FakeRetriever([retrieved(TRACK, 0.9)]), generator)
    await chat.answer("track my order", session_id="s1")
    await chat.answer("and it?", session_id="s2")
    await chat.answer("and that one?")
    assert generator.histories[1] == ()
    assert generator.histories[2] == ()
    assert await memory.recent(None) == ()


async def test_every_reply_is_logged_for_feedback() -> None:
    chat, _, replies = with_memory(FakeRetriever([retrieved(TRACK, 0.9)]))
    response = await chat.answer("track my order")
    record = await replies.find(response.message_id)
    assert record is not None
    assert (record.faq_id, record.mode, record.confidence) == (1, "extractive", 0.9)


async def test_follow_up_searches_with_the_previous_question() -> None:
    retriever = FakeRetriever([retrieved(TRACK, 0.9)])
    chat, _, _ = with_memory(retriever)
    await chat.answer("can I track my parcel", session_id="s1")
    await chat.answer("how long does it take?", session_id="s1")
    queries = [query for query, _ in retriever.calls]
    assert "can I track my parcel how long does it take?" in queries


async def test_rag_cache_key_depends_on_history() -> None:
    generator = FakeGenerator(mode="rag", result=GeneratedAnswer(text="t", mode="rag"))
    retriever = FakeRetriever([retrieved(TRACK, 0.9)])
    chat, _, _ = with_memory(retriever, generator)
    await chat.answer("I forgot my password", session_id="a")
    await chat.answer("I forgot my password", session_id="b")  # no history: cache hit
    await chat.answer("hello there", session_id="a")
    await chat.answer("I forgot my password", session_id="a")  # same text, new history
    assert len(generator.calls) == 3
