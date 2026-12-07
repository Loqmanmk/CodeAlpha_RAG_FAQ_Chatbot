"""Rate limiting for public endpoints.

The storage URI comes from settings: ``memory://`` for a single instance,
``redis://...`` when the API is scaled horizontally, with no code change.
"""

from http import HTTPStatus

from fastapi import Request
from fastapi.responses import JSONResponse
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


async def rate_limit_exceeded_handler(_: Request, exc: Exception) -> JSONResponse:
    """Answer 429 in the standard error shape."""
    assert isinstance(exc, RateLimitExceeded)  # noqa: S101 - narrowing for the type checker
    return error_response(
        HTTPStatus.TOO_MANY_REQUESTS,
        "rate_limited",
        "You're sending messages a bit too fast. Please wait a moment and try again.",
    )
