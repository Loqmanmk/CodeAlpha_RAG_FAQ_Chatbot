"""Admin sign-in and sign-out (session in an httpOnly cookie)."""

from fastapi import APIRouter, Request, Response, status

from app.api.deps import (
    SESSION_COOKIE,
    AdminDep,
    AuthServiceDep,
    LoginThrottleDep,
    SettingsDep,
)
from app.api.v1.schemas import ErrorResponse, LoginRequest, SessionOut
from app.core.exceptions import TooManyAttemptsError

router = APIRouter(prefix="/auth", tags=["auth"])

COOKIE_PATH = "/api/v1"
UNKNOWN_CLIENT = "unknown"


@router.post(
    "/login",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Sign in as admin",
    responses={
        401: {"model": ErrorResponse},
        429: {"model": ErrorResponse},
        503: {"model": ErrorResponse},
    },
)
async def login(
    body: LoginRequest,
    request: Request,
    response: Response,
    *,
    auth: AuthServiceDep,
    throttle: LoginThrottleDep,
    settings: SettingsDep,
) -> None:
    """Check credentials and set the session cookie.

    The token lives in an httpOnly cookie (unreadable by JavaScript, so XSS
    can't steal it), Secure (HTTPS only) and SameSite=Strict (not sent on
    cross-site requests, which blocks CSRF on the write endpoints).
    """
    client = request.client.host if request.client else UNKNOWN_CLIENT
    if not throttle.allow(client):
        raise TooManyAttemptsError
    token = await auth.login(body.username, body.password)
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(auth.token_ttl.total_seconds()),
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Sign out")
async def logout(response: Response, settings: SettingsDep) -> None:
    """Clear the session cookie (safe to call when not signed in)."""
    response.delete_cookie(
        SESSION_COOKIE,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="strict",
    )


@router.get(
    "/me",
    summary="Current admin session",
    responses={401: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def me(username: AdminDep) -> SessionOut:
    """Who is signed in; 401 when the session is missing or expired."""
    return SessionOut(username=username, role="admin")
