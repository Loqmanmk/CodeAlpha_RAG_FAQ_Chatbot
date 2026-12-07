from app.core.config import Settings
from app.generation.extractive import ExtractiveAnswerGenerator
from app.generation.factory import build_generator
from tests.fakes import make_faq, retrieved


async def test_returns_best_faq_answer_verbatim() -> None:
    sources = [
        retrieved(make_faq(1, "Best question?", answer="The best answer."), 0.9),
        retrieved(make_faq(2, "Other question?", answer="Another answer."), 0.4),
    ]
    answer = await ExtractiveAnswerGenerator().generate("anything", sources)
    assert answer.text == "The best answer."
    assert answer.mode == "extractive"


def test_factory_defaults_to_extractive() -> None:
    generator = build_generator(Settings(_env_file=None))
    assert isinstance(generator, ExtractiveAnswerGenerator)
    assert generator.mode == "extractive"
