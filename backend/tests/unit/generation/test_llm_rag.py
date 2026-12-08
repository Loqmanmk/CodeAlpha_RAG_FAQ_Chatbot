"""RAG generator: grounding, citations, declining, and the fallback that never breaks the chat."""

from collections.abc import Sequence

from app.domain.models import AnswerDelta, GeneratedAnswer
from app.generation.llm_clients.base import LlmChunk
from app.generation.llm_rag import LlmAnswerGenerator
from app.generation.prompts import NO_ANSWER
from tests.fakes import FakeLlmClient, make_faq, retrieved

DELIVERY = make_faq(10, "How long does delivery take?", answer="3 to 5 business days.")
COST = make_faq(9, "How much does shipping cost?", answer="Free over $50.")
SOURCES = [retrieved(DELIVERY, 0.9), retrieved(COST, 0.5)]


def chunks(*texts: str) -> list[LlmChunk]:
    return [LlmChunk(text=t) for t in texts]


async def run(client: FakeLlmClient) -> tuple[list[str], GeneratedAnswer]:
    generator = LlmAnswerGenerator(client, max_tokens=100, temperature=0.1)
    events: Sequence[AnswerDelta | GeneratedAnswer] = [
        e async for e in generator.stream("when does it arrive?", SOURCES)
    ]
    *deltas, final = events
    assert isinstance(final, GeneratedAnswer)
    assert all(isinstance(d, AnswerDelta) for d in deltas)
    return [d.text for d in deltas if isinstance(d, AnswerDelta)], final


async def test_streams_and_returns_a_cited_answer() -> None:
    client = FakeLlmClient(
        [
            *chunks("It takes ", "3 to 5 business days [1]."),
            LlmChunk(prompt_tokens=80, completion_tokens=9),
        ]
    )
    deltas, final = await run(client)

    assert deltas == ["It takes ", "3 to 5 business days [1]."]
    assert final == GeneratedAnswer(
        text="It takes 3 to 5 business days.", mode="rag", cited_faq_ids=(10,)
    )
    (messages,) = client.received
    assert "when does it arrive?" in messages[1].content


async def test_uncited_answer_keeps_all_sources() -> None:
    _, final = await run(FakeLlmClient(chunks("Usually a few days.")))
    assert final.cited_faq_ids is None


async def test_model_can_decline() -> None:
    _, final = await run(FakeLlmClient(chunks("I don't know based on ", "our help center.")))
    assert final == GeneratedAnswer(text=NO_ANSWER, mode="rag", declined=True)


async def test_provider_failure_falls_back_to_the_curated_answer() -> None:
    deltas, final = await run(FakeLlmClient(chunks("It takes"), fail_after=0))
    assert deltas == []
    assert final.text == DELIVERY.answer
    assert final.mode == "extractive"


async def test_failure_mid_stream_still_ends_with_a_safe_answer() -> None:
    deltas, final = await run(FakeLlmClient(chunks("It takes ", "3 to"), fail_after=1))
    assert deltas == ["It takes "]  # partial text was shown...
    assert final.text == DELIVERY.answer  # ...and the final answer replaces it
    assert final.mode == "extractive"


async def test_empty_output_falls_back() -> None:
    _, final = await run(FakeLlmClient(chunks("   ")))
    assert final.mode == "extractive"
    assert final.text == DELIVERY.answer


def test_mode_is_rag() -> None:
    assert LlmAnswerGenerator(FakeLlmClient(), max_tokens=10, temperature=0).mode == "rag"
