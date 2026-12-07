"""ChatService orchestration, tested with fakes (no models, no index)."""

import pytest

from app.services import chat_service as chat_service_module
from app.services.chat_service import ChatService
from app.services.messages import NO_MATCH_ANSWER
from tests.fakes import FakeGenerator, FakeRetriever, make_faq, retrieved

TRACK = make_faq(1, "How do I track my order?")
DELIVERY = make_faq(2, "How long does delivery take?")


async def test_answers_with_generator_and_top_score() -> None:
    retriever = FakeRetriever([retrieved(TRACK, 0.82), retrieved(DELIVERY, 0.31)])
    generator = FakeGenerator()
    response = await ChatService(retriever, generator, top_k=3).answer("track order")

    assert response.answer == "generated:1"
    assert response.confidence == 0.82
    assert [s.faq.id for s in response.sources] == [1, 2]
    assert response.is_fallback is False
    assert response.mode == "extractive"
    assert generator.calls == [("track order", 2)]


async def test_passes_top_k_to_retriever() -> None:
    retriever = FakeRetriever([retrieved(TRACK, 0.5)])
    await ChatService(retriever, FakeGenerator(), top_k=5).answer("hello")
    assert retriever.calls == [("hello", 5)]


async def test_no_match_returns_polite_fallback_without_calling_generator() -> None:
    generator = FakeGenerator()
    response = await ChatService(FakeRetriever(), generator, top_k=3).answer("pizza?")

    assert response.is_fallback is True
    assert response.answer == NO_MATCH_ANSWER
    assert response.confidence == 0.0
    assert response.sources == ()
    assert generator.calls == []


class RecordingLogger:
    def __init__(self) -> None:
        self.entries: list[dict[str, object]] = []

    def info(self, event: str, **fields: object) -> None:
        self.entries.append({"event": event, **fields})


async def test_logs_metadata_but_never_the_message(monkeypatch: pytest.MonkeyPatch) -> None:
    recorder = RecordingLogger()
    monkeypatch.setattr(chat_service_module, "logger", recorder)
    retriever = FakeRetriever([retrieved(TRACK, 0.9)])
    private_text = "my card number is 4111 1111"
    await ChatService(retriever, FakeGenerator(), top_k=3).answer(private_text)

    (entry,) = [e for e in recorder.entries if e["event"] == "chat_answered"]
    assert entry["top_score"] == 0.9
    assert entry["top_faq_id"] == 1
    assert entry["message_chars"] == len(private_text)
    assert "latency_ms" in entry
    assert all(private_text not in str(value) for value in entry.values())


@pytest.mark.parametrize("score", [0.01, 1.0])
async def test_confidence_mirrors_best_score(score: float) -> None:
    retriever = FakeRetriever([retrieved(TRACK, score)])
    response = await ChatService(retriever, FakeGenerator(), top_k=1).answer("q")
    assert response.confidence == score
