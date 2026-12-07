"""Response and request schemas shared by v1 routers."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    """Base for API schemas: immutable and strict about unknown fields."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class ErrorBody(ApiModel):
    """Machine-readable code plus a human-friendly message."""

    code: str
    message: str


class ErrorResponse(ApiModel):
    """The single error envelope every endpoint returns on failure."""

    error: ErrorBody


class HealthResponse(ApiModel):
    """Liveness: the process is up and serving requests."""

    status: Literal["ok"]
    version: str
    environment: str


class ReadinessResponse(ApiModel):
    """Readiness: dependencies (models, index) are loaded."""

    status: Literal["ready"]
