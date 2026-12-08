from pydantic import SecretStr

from app.core.config import Settings
from app.domain.models import AnswerDelta, GeneratedAnswer
from app.generation.extractive import ExtractiveAnswerGenerator
from app.generation.factory import build_generator, build_llm_client
from app.generation.llm_clients.ollama import OllamaClient
from app.generation.llm_clients.openai_compatible import GroqClient, OpenAIClient
from app.generation.llm_rag import LlmAnswerGenerator
from tests.fakes import FakeLlmClient, make_faq, retrieved

SOURCES = [
    retrieved(make_faq(1, "Best question?", answer="The best answer."), 0.9),
    retrieved(make_faq(2, "Other question?", answer="Another answer."), 0.4),
]


async def test_streams_only_the_final_answer() -> None:
    events = [e async for e in ExtractiveAnswerGenerator().stream("anything", SOURCES)]
    assert events == [GeneratedAnswer(text="The best answer.", mode="extractive")]
    assert not any(isinstance(e, AnswerDelta) for e in events)


def test_answer_keeps_every_source() -> None:
    answer = ExtractiveAnswerGenerator().answer(SOURCES)
    assert answer.cited_faq_ids is None  # related FAQs stay visible as sources


def test_factory_defaults_to_extractive_without_llm() -> None:
    settings = Settings(_env_file=None)
    assert build_llm_client(settings) is None
    generator = build_generator(settings, None)
    assert isinstance(generator, ExtractiveAnswerGenerator)
    assert generator.mode == "extractive"


def test_factory_builds_rag_with_a_client() -> None:
    generator = build_generator(Settings(_env_file=None), FakeLlmClient())
    assert isinstance(generator, LlmAnswerGenerator)
    assert generator.mode == "rag"


async def test_factory_picks_each_provider_adapter() -> None:
    key = SecretStr("sk-test")
    cases = [
        (Settings(_env_file=None, llm_provider="ollama", llm_model="m"), OllamaClient),
        (Settings(_env_file=None, llm_provider="groq", llm_model="m", llm_api_key=key), GroqClient),
        (
            Settings(_env_file=None, llm_provider="openai", llm_model="m", llm_api_key=key),
            OpenAIClient,
        ),
    ]
    for settings, expected in cases:
        client = build_llm_client(settings)
        assert isinstance(client, expected)
        await client.aclose()
