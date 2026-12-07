"""Build the configured answer generator (Factory)."""

from app.core.config import Settings
from app.domain.interfaces import AnswerGenerator
from app.generation.extractive import ExtractiveAnswerGenerator


def build_generator(settings: Settings) -> AnswerGenerator:
    """Extractive for now; the optional RAG generator plugs in here later."""
    del settings
    return ExtractiveAnswerGenerator()
