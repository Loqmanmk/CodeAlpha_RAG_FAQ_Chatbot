"""Composition root: the one place where concrete classes are chosen and wired.

Everything else depends on abstractions (``Retriever``, ``AnswerGenerator``,
``Cache``, ``FaqRepository``...). Changing an implementation means changing
a factory called from here, never a service or a router.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import Engine

from app.caching.factory import ClosableCache, build_cache
from app.core.config import Settings
from app.core.logging import get_logger
from app.domain.interfaces import (
    AnswerGenerator,
    FaqRepository,
    FaqSource,
    IndexedRetriever,
    TextPreprocessor,
)
from app.domain.models import Faq
from app.generation.factory import build_generator, build_llm_client
from app.generation.llm_clients.base import LlmClient
from app.nlp.factory import build_preprocessor
from app.persistence.db import create_db_engine
from app.persistence.faq_repository import SqlFaqRepository
from app.persistence.feedback_repository import SqlFeedbackRepository
from app.persistence.json_source import JsonFaqSource
from app.retrieval.factory import build_retriever
from app.services.chat_service import AnswerPolicy, ChatService
from app.services.conversation import ConversationMemory
from app.services.events import EventBus, FaqsChanged
from app.services.faq_admin_service import FaqAdminService
from app.services.feedback_service import FeedbackService, ReplyLog
from app.services.index_updater import IndexUpdater

logger = get_logger(__name__)


@dataclass(frozen=True, slots=True)
class Resources:
    """Long-lived, shared objects created once at startup."""

    engine: Engine
    faqs: Sequence[Faq]
    preprocessor: TextPreprocessor
    retriever: IndexedRetriever
    generator: AnswerGenerator
    llm_client: LlmClient | None
    cache: ClosableCache
    session_store: ClosableCache
    chat_service: ChatService
    faq_admin_service: FaqAdminService
    feedback_service: FeedbackService


def answer_policy(settings: Settings) -> AnswerPolicy:
    """Threshold and suggestion rules, straight from configuration."""
    return AnswerPolicy(
        top_k=settings.retrieval_top_k,
        confidence_threshold=settings.confidence_threshold,
        suggestion_count=settings.suggestion_count,
        suggestion_min_score=settings.suggestion_min_score,
    )


def load_knowledge_base(settings: Settings, repository: FaqRepository) -> Sequence[Faq]:
    """The database is the source of truth; the JSON file only seeds it once."""
    seed: FaqSource = JsonFaqSource(settings.faq_seed_path)
    inserted = repository.seed(seed.load()) if repository.count() == 0 else 0
    if inserted:
        logger.info("database_seeded", faq_count=inserted)
    return repository.search()


def build_resources(settings: Settings) -> Resources:
    """Load data and models, build the index and wire the services.

    Blocking (disk, model loading, embeddings): run it in a worker thread.
    """
    engine = create_db_engine(settings.database_url)
    try:
        repository = SqlFaqRepository(engine)
        faqs = load_knowledge_base(settings, repository)
        preprocessor = build_preprocessor(settings)
        retriever = build_retriever(settings, preprocessor, faqs)
        cache = build_cache(settings)
        # Sessions and reply ids get their own store, so busy answer caching can't
        # evict them (same backend type: memory, or Redis when scaled out).
        session_store = build_cache(settings)
        # Last: nothing after it can fail, so its HTTP connections can't leak on a bad start.
        llm_client = build_llm_client(settings)
        generator = build_generator(settings, llm_client)
    except Exception:
        engine.dispose()  # failed startup must not leak open database connections
        raise

    # Observer: every FAQ change rebuilds the index. Cached answers go stale on
    # their own, because cache keys include the index fingerprint.
    events: EventBus[FaqsChanged] = EventBus()
    events.subscribe(IndexUpdater(retriever))

    replies = ReplyLog(session_store, ttl_seconds=settings.feedback_window_seconds)
    memory = ConversationMemory(
        session_store,
        max_turns=settings.memory_turns,
        ttl_seconds=settings.memory_ttl_seconds,
        context_margin=settings.memory_context_margin,
    )
    chat_service = ChatService(
        retriever,
        generator,
        answer_policy(settings),
        cache,
        cache_ttl_seconds=settings.cache_ttl_seconds,
        memory=memory,
        replies=replies,
    )
    return Resources(
        engine=engine,
        faqs=faqs,
        preprocessor=preprocessor,
        retriever=retriever,
        generator=generator,
        llm_client=llm_client,
        cache=cache,
        session_store=session_store,
        chat_service=chat_service,
        faq_admin_service=FaqAdminService(repository, events),
        feedback_service=FeedbackService(SqlFeedbackRepository(engine), replies, repository),
    )
