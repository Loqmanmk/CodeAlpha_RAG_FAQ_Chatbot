"""Domain exception hierarchy and global handlers.

All errors leave the API in one shape, ``{"error": {"code", "message"}}``,
so clients need a single error-handling path. Internal details stay in the
server logs, correlated by request id.
"""

from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger

logger = get_logger(__name__)


class AppError(Exception):
    """Base class for expected, client-safe errors."""

    code: str = "app_error"
    status_code: int = HTTPStatus.BAD_REQUEST
    message: str = "Something went wrong with this request."

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.message
        super().__init__(self.message)


class NotFoundError(AppError):
    """The requested resource does not exist."""

    code = "not_found"
    status_code = HTTPStatus.NOT_FOUND
    message = "We couldn't find what you were looking for."


class DuplicateQuestionError(AppError):
    """Another FAQ already asks the same question."""

    code = "duplicate_question"
    status_code = HTTPStatus.CONFLICT
    message = "A FAQ with this question already exists."


class ReplyExpiredError(AppError):
    """Feedback for a reply this server doesn't know (unknown id or too old)."""

    code = "reply_not_found"
    status_code = HTTPStatus.NOT_FOUND
    message = "This answer can no longer be rated."


class AuthenticationRequiredError(AppError):
    """No valid admin session."""

    code = "authentication_required"
    status_code = HTTPStatus.UNAUTHORIZED
    message = "Please sign in to continue."


class InvalidCredentialsError(AppError):
    """Wrong username or password (deliberately not saying which)."""

    code = "invalid_credentials"
    status_code = HTTPStatus.UNAUTHORIZED
    message = "Wrong username or password."


class TooManyAttemptsError(AppError):
    """Too many sign-in attempts from one address."""

    code = "rate_limited"
    status_code = HTTPStatus.TOO_MANY_REQUESTS
    message = "Too many sign-in attempts. Please wait a minute and try again."


class AdminDisabledError(AppError):
    """Admin credentials are not configured on this server."""

    code = "admin_disabled"
    status_code = HTTPStatus.SERVICE_UNAVAILABLE
    message = "The admin panel isn't set up on this server."


class ServiceUnavailableError(AppError):
    """A dependency (models, index, database) is not ready yet."""

    code = "service_unavailable"
    status_code = HTTPStatus.SERVICE_UNAVAILABLE
    message = "The service is starting up. Please try again in a moment."


class InvalidDatasetError(AppError):
    """The FAQ data is missing or malformed: an operator problem, never the user's."""

    code = "invalid_dataset"
    status_code = HTTPStatus.INTERNAL_SERVER_ERROR

    def __init__(self, detail: str) -> None:
        # The detail is for logs only; clients get the generic, safe message.
        super().__init__("The knowledge base is temporarily unavailable.")
        self.detail = detail

    def __str__(self) -> str:
        return self.detail


class CacheError(Exception):
    """The cache backend failed. Internal only: callers degrade to no cache."""


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    """Build the single, consistent error payload."""
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


async def _app_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)  # noqa: S101 - narrowing for the type checker
    return error_response(exc.status_code, exc.code, exc.message)


async def _http_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    status = HTTPStatus(exc.status_code)
    code = status.phrase.lower().replace(" ", "_")
    return error_response(exc.status_code, code, status.phrase + ".")


async def _validation_error_handler(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    fields = sorted({".".join(str(p) for p in err.get("loc", ())[1:]) for err in exc.errors()})
    detail = f" Check: {', '.join(f for f in fields if f)}." if any(fields) else ""
    return error_response(
        HTTPStatus.UNPROCESSABLE_CONTENT,
        "validation_error",
        f"Some of the information sent isn't valid.{detail}",
    )


async def _unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
    # Full traceback goes to the logs (with the request id); the client gets nothing internal.
    logger.exception("unhandled_error", error_type=type(exc).__name__)
    return error_response(
        HTTPStatus.INTERNAL_SERVER_ERROR,
        "internal_error",
        "Something went wrong on our side. Please try again.",
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach every handler so no error escapes in a different shape."""
    app.add_exception_handler(AppError, _app_error_handler)
    app.add_exception_handler(StarletteHTTPException, _http_error_handler)
    app.add_exception_handler(RequestValidationError, _validation_error_handler)
    app.add_exception_handler(Exception, _unhandled_error_handler)
