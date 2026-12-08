"""Dependency wiring for the HTTP layer.

Routers ask for abstractions here; the concrete objects are built once in the
app lifespan (composition root) and read from ``app.state``. This keeps the
services unaware of FastAPI (Dependency Inversion).
"""

from typing import Annotated, Final

from fastapi import Cookie, Depends, Request

from app.core.config import Settings
from app.core.exceptions import (
    AdminDisabledError,
    AuthenticationRequiredError,
    ServiceUnavailableError,
)
from app.core.rate_limit import Throttle
from app.services.auth_service import AuthService
from app.services.chat_service import ChatService
from app.services.faq_admin_service import FaqAdminService
from app.services.feedback_service import FeedbackService

SESSION_COOKIE: Final = "faq_admin_session"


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


def get_faq_admin_service(request: Request) -> FaqAdminService:
    """Return the FAQ service, or 503 while the app is starting."""
    service: FaqAdminService | None = getattr(request.app.state, "faq_admin_service", None)
    if service is None:
        raise ServiceUnavailableError
    return service


def get_feedback_service(request: Request) -> FeedbackService:
    """Return the feedback service, or 503 while the app is starting."""
    service: FeedbackService | None = getattr(request.app.state, "feedback_service", None)
    if service is None:
        raise ServiceUnavailableError
    return service


def get_auth_service(request: Request) -> AuthService:
    """Return the auth service (built with the app, no I/O)."""
    service: AuthService = request.app.state.auth_service
    return service


def get_login_throttle(request: Request) -> Throttle:
    """Return the brute-force limiter for sign-in."""
    throttle: Throttle = request.app.state.login_throttle
    return throttle


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def require_admin(
    auth: AuthServiceDep,
    session: Annotated[str | None, Cookie(alias=SESSION_COOKIE)] = None,
) -> str:
    """Guard for write endpoints: the signed-in admin's username, or 401."""
    if not auth.enabled:
        raise AdminDisabledError
    username = auth.identify(session)
    if username is None:
        raise AuthenticationRequiredError
    return username


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
ChatServiceDep = Annotated[ChatService, Depends(get_chat_service)]
FaqAdminServiceDep = Annotated[FaqAdminService, Depends(get_faq_admin_service)]
FeedbackServiceDep = Annotated[FeedbackService, Depends(get_feedback_service)]
LoginThrottleDep = Annotated[Throttle, Depends(get_login_throttle)]
AdminDep = Annotated[str, Depends(require_admin)]
