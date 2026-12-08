"""Rate limiting for public endpoints.

The storage URI comes from settings: ``memory://`` for a single instance,
``redis://...`` when the API is scaled horizontally, with no code change.
"""

from http import HTTPStatus

from fastapi import Request
from fastapi.responses import JSONResponse
from limits import parse
from limits.storage import storage_from_string
from limits.strategies import MovingWindowRateLimiter
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.core.config import Settings
from app.core.exceptions import error_response


def build_limiter(settings: Settings) -> Limiter:
    """Create the limiter from settings (Factory keeps config out of call sites)."""
    return Limiter(
        key_func=get_remote_address,
        default_limits=[settings.rate_limit_default],
        storage_uri=settings.rate_limit_storage_uri,
        headers_enabled=False,
    )


class Throttle:
    """A named, stricter limit for one sensitive action (e.g. admin login).

    Shares the configured storage, so with Redis the limit holds across instances.
    """

    def __init__(self, scope: str, rate: str, storage_uri: str) -> None:
        self._scope = scope
        self._item = parse(rate)
        self._limiter = MovingWindowRateLimiter(storage_from_string(storage_uri))

    def allow(self, key: str) -> bool:
        """Record one attempt for ``key``; False once the limit is reached."""
        return self._limiter.hit(self._item, self._scope, key)


def build_login_throttle(settings: Settings) -> Throttle:
    """Brute-force protection for the admin sign-in."""
    return Throttle("admin-login", settings.rate_limit_login, settings.rate_limit_storage_uri)


async def rate_limit_exceeded_handler(_: Request, exc: Exception) -> JSONResponse:
    """Answer 429 in the standard error shape."""
    assert isinstance(exc, RateLimitExceeded)  # noqa: S101 - narrowing for the type checker
    return error_response(
        HTTPStatus.TOO_MANY_REQUESTS,
        "rate_limited",
        "You're sending messages a bit too fast. Please wait a moment and try again.",
    )
