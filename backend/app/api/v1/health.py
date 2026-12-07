"""Liveness and readiness probes for Docker, orchestrators and uptime checks."""

from fastapi import APIRouter, Request

from app.api.deps import SettingsDep
from app.api.v1.schemas import ErrorResponse, HealthResponse, ReadinessResponse
from app.core.exceptions import ServiceUnavailableError
from app.domain.interfaces import AnswerGenerator, Indexable

router = APIRouter(tags=["health"])


@router.get("/health", summary="Liveness probe")
async def health(request: Request, settings: SettingsDep) -> HealthResponse:
    """Cheap check that never touches dependencies, so restarts stay rare."""
    retriever: Indexable | None = getattr(request.app.state, "retriever", None)
    generator: AnswerGenerator | None = getattr(request.app.state, "generator", None)
    return HealthResponse(
        status="ok",
        version=settings.version,
        environment=settings.environment,
        index_size=retriever.size if retriever else 0,
        mode=generator.mode if generator else "extractive",
    )


@router.get(
    "/ready",
    summary="Readiness probe",
    responses={503: {"model": ErrorResponse}},
)
async def ready(request: Request) -> ReadinessResponse:
    """Report ready only once startup work (models, index) has finished."""
    if not getattr(request.app.state, "ready", False):
        raise ServiceUnavailableError
    return ReadinessResponse(status="ready")
