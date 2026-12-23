"""Turns errors into responses, in one place."""

import psycopg
import structlog
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from coverlane.infrastructure.access_tokens import InvalidTokenError, KeysUnavailableError

_logger = structlog.get_logger(__name__)


class NoOrganizationError(Exception):
    """The user is signed in but belongs to no organization."""


class ErrorResponse(BaseModel):
    # For programs. The message is for people and may change.
    code: str
    message: str


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(InvalidTokenError, _not_signed_in)
    app.add_exception_handler(NoOrganizationError, _no_organization)
    app.add_exception_handler(KeysUnavailableError, _keys_unavailable)
    app.add_exception_handler(psycopg.Error, _database_error)


def _not_signed_in(_request: Request, _error: Exception) -> JSONResponse:
    response = _response(status.HTTP_401_UNAUTHORIZED, "not_signed_in", "Sign in to continue.")
    response.headers["WWW-Authenticate"] = "Bearer"
    return response


def _no_organization(_request: Request, _error: Exception) -> JSONResponse:
    return _response(
        status.HTTP_403_FORBIDDEN,
        "no_organization",
        "Your account does not belong to an organization.",
    )


def _keys_unavailable(_request: Request, _error: Exception) -> JSONResponse:
    _logger.warning("signing_keys_unavailable")
    return _unavailable()


def _database_error(_request: Request, error: Exception) -> JSONResponse:
    # The driver's message can include customer data, so log only the type.
    _logger.error("database_error", error_type=type(error).__name__)
    if isinstance(error, psycopg.OperationalError):
        return _unavailable()
    return _response(
        status.HTTP_500_INTERNAL_SERVER_ERROR, "internal_error", "Something went wrong."
    )


def _unavailable() -> JSONResponse:
    return _response(
        status.HTTP_503_SERVICE_UNAVAILABLE, "unavailable", "Please try again in a moment."
    )


def _response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(ErrorResponse(code=code, message=message).model_dump(), status_code)
