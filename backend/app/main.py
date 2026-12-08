"""Application factory and lifespan.

Heavy resources (spaCy, embedding model, index) are created once in the
lifespan and shared through ``app.state`` (Singleton through lifespan), so
each request reuses them instead of reloading models.
"""

import asyncio
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIASGIMiddleware

from app.api.v1 import health
from app.api.v1.router import api_router
from app.container import build_resources
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import (
    REQUEST_ID_HEADER,
    RequestContextMiddleware,
    SecurityHeadersMiddleware,
)
from app.core.rate_limit import (
    build_limiter,
    build_login_throttle,
    rate_limit_exceeded_handler,
)
from app.services.auth_service import AuthService

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Load shared resources at startup and release them at shutdown."""
    settings: Settings = app.state.settings
    logger.info("startup", environment=settings.environment, version=settings.version)
    started = time.perf_counter()
    # Model loading and indexing are CPU/disk bound: keep them off the event loop.
    # Startup errors (bad dataset, missing model) propagate and stop the app: fail fast.
    resources = await asyncio.to_thread(build_resources, settings)
    app.state.faqs = resources.faqs
    app.state.preprocessor = resources.preprocessor
    app.state.retriever = resources.retriever
    app.state.generator = resources.generator
    app.state.chat_service = resources.chat_service
    app.state.faq_admin_service = resources.faq_admin_service
    app.state.feedback_service = resources.feedback_service
    if not settings.admin_enabled:
        logger.warning("admin_disabled", hint="set APP_ADMIN_* and APP_JWT_SECRET to enable")
    logger.info(
        "resources_loaded",
        faq_count=len(resources.faqs),
        index_size=resources.retriever.size,
        retriever=resources.retriever.name,
        mode=resources.generator.mode,
        spacy_model=settings.spacy_model,
        embedding_model=settings.embedding_model if settings.retriever != "tfidf" else None,
        llm_provider=settings.llm_provider,
        llm_model=settings.llm_model,
        cache="redis" if settings.cache_url.startswith("redis") else "memory",
        load_ms=round((time.perf_counter() - started) * 1000, 1),
    )
    app.state.ready = True
    try:
        yield
    finally:
        app.state.ready = False
        await resources.cache.close()
        await resources.session_store.close()
        if resources.llm_client is not None:
            await resources.llm_client.aclose()
        resources.engine.dispose()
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
        # No "/faqs/" -> "/faqs" redirects: behind a proxy they can point clients at
        # the internal hostname (e.g. http://backend:8000). Wrong paths simply 404.
        redirect_slashes=False,
    )
    app.state.settings = settings
    app.state.ready = False

    limiter = build_limiter(settings)
    # Probes are polled by Docker and load balancers; they must never be throttled.
    limiter.exempt(health.health)
    limiter.exempt(health.ready)
    app.state.limiter = limiter
    app.state.login_throttle = build_login_throttle(settings)
    app.state.auth_service = AuthService(settings)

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
