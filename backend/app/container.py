"""Composition root: the one place where concrete classes are chosen and wired.

Everything else depends on abstractions (``Retriever``, ``AnswerGenerator``,
``Cache``...). Changing an implementation means changing a factory called
from here, never a service or a router.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.caching.factory import ClosableCache, build_cache
from app.core.config import Settings
from app.domain.interfaces import AnswerGenerator, FaqSource, IndexedRetriever, TextPreprocessor
from app.domain.models import Faq
from app.generation.factory import build_generator
from app.nlp.factory import build_preprocessor
from app.persistence.json_source import JsonFaqSource
from app.retrieval.factory import build_retriever
from app.services.chat_service import AnswerPolicy, ChatService


@dataclass(frozen=True, slots=True)
class Resources:
    """Long-lived, shared objects created once at startup."""

    faqs: Sequence[Faq]
    preprocessor: TextPreprocessor
    retriever: IndexedRetriever
    generator: AnswerGenerator
    cache: ClosableCache
    chat_service: ChatService


def answer_policy(settings: Settings) -> AnswerPolicy:
    """Threshold and suggestion rules, straight from configuration."""
    return AnswerPolicy(
        top_k=settings.retrieval_top_k,
        confidence_threshold=settings.confidence_threshold,
        suggestion_count=settings.suggestion_count,
        suggestion_min_score=settings.suggestion_min_score,
    )


def build_resources(settings: Settings) -> Resources:
    """Load data and models, build the index and wire the services.

    Blocking (disk, model loading, embeddings): run it in a worker thread.
    """
    source: FaqSource = JsonFaqSource(settings.faq_seed_path)
    faqs = source.load()
    preprocessor = build_preprocessor(settings)
    retriever = build_retriever(settings, preprocessor, faqs)
    generator = build_generator(settings)
    cache = build_cache(settings)
    chat_service = ChatService(
        retriever,
        generator,
        answer_policy(settings),
        cache,
        cache_ttl_seconds=settings.cache_ttl_seconds,
    )
    return Resources(faqs, preprocessor, retriever, generator, cache, chat_service)
