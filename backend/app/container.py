"""Composition root: the one place where concrete classes are chosen and wired.

Everything else depends on abstractions (``Retriever``, ``AnswerGenerator``,
``TextPreprocessor``...). Changing an implementation means changing a factory
called from here, never a service or a router.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.core.config import Settings
from app.domain.interfaces import AnswerGenerator, FaqSource, IndexedRetriever, TextPreprocessor
from app.domain.models import Faq
from app.generation.factory import build_generator
from app.nlp.factory import build_preprocessor
from app.persistence.json_source import JsonFaqSource
from app.retrieval.factory import build_retriever
from app.services.chat_service import ChatService


@dataclass(frozen=True, slots=True)
class Resources:
    """Long-lived, shared objects created once at startup."""

    faqs: Sequence[Faq]
    preprocessor: TextPreprocessor
    retriever: IndexedRetriever
    generator: AnswerGenerator
    chat_service: ChatService


def build_resources(settings: Settings) -> Resources:
    """Load data and models, build the index and wire the services.

    Blocking (disk, model loading, matrix maths): run it in a worker thread.
    """
    source: FaqSource = JsonFaqSource(settings.faq_seed_path)
    faqs = source.load()
    preprocessor = build_preprocessor(settings)
    retriever = build_retriever(settings, preprocessor, faqs)
    generator = build_generator(settings)
    chat_service = ChatService(retriever, generator, top_k=settings.retrieval_top_k)
    return Resources(faqs, preprocessor, retriever, generator, chat_service)
