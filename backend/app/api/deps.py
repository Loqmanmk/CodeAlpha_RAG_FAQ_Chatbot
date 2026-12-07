"""Dependency wiring for the HTTP layer.

Routers ask for abstractions here; the concrete objects are built once in the
app lifespan (composition root) and read from ``app.state``. This keeps the
services unaware of FastAPI (Dependency Inversion).
"""

from typing import Annotated

from fastapi import Depends, Request

from app.core.config import Settings
from app.core.exceptions import ServiceUnavailableError
from app.services.chat_service import ChatService


def get_app_settings(request: Request) -> Settings:
    """Return the settings the running app was built with."""
    settings: Settings = request.app.state.settings
    return settings


def get_chat_service(request: Request) -> ChatService:
    """Return the shared chat service, or 503 while models are still loading."""
    service: ChatService | None = getattr(request.app.state, "chat_service", None)
    if service is None:
        raise ServiceUnavailableError
    return service


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]
