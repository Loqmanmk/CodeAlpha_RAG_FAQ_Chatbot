"""Application factory and lifespan.

Heavy resources (spaCy, embedding model, index) are created once in the
lifespan and shared through ``app.state`` (Singleton through lifespan), so
each request reuses them instead of reloading models.
"""

import asyncio
import time
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIASGIMiddleware

from app.api.v1 import health
from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import (
    REQUEST_ID_HEADER,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.rate_limit import build_limiter, rate_limit_exceeded_handler
from app.domain.interfaces import FaqSource
from app.domain.models import Faq
from app.nlp.factory import build_preprocessor
from app.nlp.pipeline import PreprocessingPipeline
from app.persistence.json_source import JsonFaqSource

logger = get_logger(__name__)


def _load_resources(settings: Settings) -> tuple[Sequence[Faq], PreprocessingPipeline]:
    """Blocking startup work: validate the dataset and load the spaCy model."""
    source: FaqSource = JsonFaqSource(settings.faq_seed_path)
    return source.load(), build_preprocessor(settings)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Load shared resources at startup and release them at shutdown."""
    settings: Settings = app.state.settings
    logger.info("startup", environment=settings.environment, version=settings.version)
    started = time.perf_counter()
    # Model loading is CPU/disk bound: keep it off the event loop.
    faqs, preprocessor = await asyncio.to_thread(_load_resources, settings)
    app.state.faqs = faqs
    app.state.preprocessor = preprocessor
    logger.info(
        "resources_loaded",
        faq_count=len(faqs),
        spacy_model=settings.spacy_model,
        load_ms=round((time.perf_counter() - started) * 1000, 1),
    )
    app.state.ready = True
    yield
    app.state.ready = False
    logger.info("shutdown")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build a fully wired app; tests pass their own settings."""
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title=settings.app_name,
        version=settings.version,
        lifespan=lifespan,
        openapi_url=f"{settings.api_prefix}/openapi.json",
    )
    app.state.settings = settings
    app.state.ready = False

    limiter = build_limiter(settings)
    # Probes are polled by Docker and load balancers; they must never be throttled.
    limiter.exempt(health.health)
    limiter.exempt(health.ready)
    app.state.limiter = limiter

    register_exception_handlers(app)
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)

    # Added inner-to-outer: the request-context middleware wraps everything.
    app.add_middleware(SlowAPIASGIMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type", REQUEST_ID_HEADER],
        expose_headers=[REQUEST_ID_HEADER],
    )
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.is_production)
    app.add_middleware(RequestContextMiddleware)

    app.include_router(api_router, prefix=settings.api_prefix)
    return app


app = create_app()
