"""Domain exceptions and the handlers that turn them into the API error envelope.

Envelope (AGENTS.md §5.4): {"error": {"code": ..., "message": ..., "details": {...}}}
"""

from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging import get_logger

logger = get_logger(__name__)


class AppError(Exception):
    """Base domain error. Subclasses set `status_code` and `code`."""

    status_code = 400
    code = "BAD_REQUEST"

    def __init__(
        self,
        message: str,
        details: dict[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}
        self.headers = headers


class NotFoundError(AppError):
    """A requested resource does not exist."""

    status_code = 404
    code = "NOT_FOUND"


class InvalidYearRangeError(AppError):
    """A year filter range where `year_from` is after `year_to`."""

    status_code = 400
    code = "INVALID_YEAR_RANGE"


class ConflictError(AppError):
    """The request conflicts with existing state (e.g. duplicate)."""

    status_code = 409
    code = "CONFLICT"


class UnauthorizedError(AppError):
    """Missing, invalid or expired credentials. Always sends `WWW-Authenticate: Bearer`."""

    status_code = 401
    code = "UNAUTHORIZED"

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message, details, headers={"WWW-Authenticate": "Bearer"})


class ForbiddenError(AppError):
    """Authenticated, but not allowed to do this (e.g. not an admin)."""

    status_code = 403
    code = "FORBIDDEN"


class RateLimitedError(AppError):
    """Too many requests from one client in the current window."""

    status_code = 429
    code = "RATE_LIMITED"


def error_response(
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Build a JSON response with the standard error envelope."""
    body = {"error": {"code": code, "message": message, "details": details or {}}}
    return JSONResponse(status_code=status_code, content=body, headers=headers)


async def _app_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, AppError)  # noqa: S101  # registered for AppError only
    return error_response(exc.status_code, exc.code, exc.message, exc.details, exc.headers)


async def _http_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)  # noqa: S101
    code = "NOT_FOUND" if exc.status_code == 404 else f"HTTP_{exc.status_code}"
    return error_response(exc.status_code, code, str(exc.detail), headers=exc.headers)


async def _validation_error(_: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    details = {"errors": [{"loc": e["loc"], "msg": e["msg"]} for e in exc.errors()]}
    return error_response(422, "VALIDATION_ERROR", "Invalid request.", details)


async def _unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error", exc_info=exc)
    return error_response(500, "INTERNAL_ERROR", "Something went wrong.")


def register_error_handlers(app: FastAPI) -> None:
    """Attach all error handlers to the app."""
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(Exception, _unexpected_error)
