"""Turns errors into responses, in one place."""

from typing import Any

import psycopg
import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from coverlane.api.run_streams import TooManyStreamsError
from coverlane.api.uploads import NotAPdfError, UploadTooLargeError
from coverlane.application.approvals import DraftNotFoundError, NotAwaitingApprovalError
from coverlane.application.checks import CannotRetryError, CheckNotFoundError
from coverlane.application.deletion import CheckRunningError
from coverlane.application.demos import DemoFullError
from coverlane.application.fields import InvalidFieldsError, NotAwaitingConfirmationError
from coverlane.application.limits import (
    SAMPLES_PER_DAY,
    UPLOADS_PER_DAY,
    SampleLimitError,
    UploadLimitError,
)
from coverlane.application.members import AlreadyHasOrganizationError, NoWorkspaceError
from coverlane.application.requirements import (
    RequirementsChangedError,
    RequirementsNotFoundError,
)
from coverlane.application.storage import MAX_FILE_BYTES, FileError, FileProblem
from coverlane.application.vendors import VendorNotFoundError
from coverlane.infrastructure.access_tokens import InvalidTokenError, KeysUnavailableError

_logger = structlog.get_logger(__name__)


class NoOrganizationError(Exception):
    """The user is signed in but belongs to no organization."""


class DemoEndedError(Exception):
    """The guest's demo has ended, and may be deleted already."""


class BreakItOffError(Exception):
    """Checks cannot be broken on purpose here."""


class DemoOffError(Exception):
    """The demo is not enabled in the settings."""


class GuestsOnlyError(Exception):
    """The caller has an account, so they have no use for a demo."""


class NotForGuestsError(Exception):
    """This needs an account."""


class ErrorResponse(BaseModel):
    # For programs. The message is for people and may change.
    code: str
    message: str


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    """Describe the errors an endpoint can answer with, for the API schema."""
    return {status_code: {"model": ErrorResponse} for status_code in status_codes}


# What every endpoint for signed-in users can answer.
SIGNED_IN_ERRORS = error_responses(
    status.HTTP_401_UNAUTHORIZED,
    status.HTTP_403_FORBIDDEN,
    status.HTTP_422_UNPROCESSABLE_CONTENT,
    status.HTTP_503_SERVICE_UNAVAILABLE,
)

_NOT_FOUND = (status.HTTP_404_NOT_FOUND, "not_found", "This does not exist.")

_NOT_WAITING = (
    status.HTTP_409_CONFLICT,
    "not_waiting",
    "This check is not waiting for this any more.",
)

# Errors that a caller can understand and act on.
_ANSWERS: dict[type[Exception], tuple[int, str, str]] = {
    NoOrganizationError: (
        status.HTTP_403_FORBIDDEN,
        "no_organization",
        "Your account does not belong to an organization.",
    ),
    NoWorkspaceError: (
        status.HTTP_403_FORBIDDEN,
        "no_organization",
        "There is no organization to delete.",
    ),
    CheckRunningError: (
        status.HTTP_409_CONFLICT,
        "check_running",
        "A check is running. Please try again in a minute.",
    ),
    DemoEndedError: (status.HTTP_403_FORBIDDEN, "demo_ended", "This demo has ended."),
    DemoOffError: (status.HTTP_403_FORBIDDEN, "demo_off", "There is no demo here."),
    BreakItOffError: (
        status.HTTP_403_FORBIDDEN,
        "break_it_off",
        "Checks cannot be broken on purpose here.",
    ),
    DemoFullError: (
        status.HTTP_409_CONFLICT,
        "demo_full",
        "Too many people are trying the demo. Please try again later.",
    ),
    GuestsOnlyError: (
        status.HTTP_403_FORBIDDEN,
        "guests_only",
        "The demo is for people without an account.",
    ),
    NotForGuestsError: (
        status.HTTP_403_FORBIDDEN,
        "not_for_guests",
        "Sign in to do this. The demo works with samples only.",
    ),
    AlreadyHasOrganizationError: (
        status.HTTP_409_CONFLICT,
        "already_has_organization",
        "Your account already belongs to an organization.",
    ),
    VendorNotFoundError: _NOT_FOUND,
    CheckNotFoundError: _NOT_FOUND,
    CannotRetryError: (
        status.HTTP_409_CONFLICT,
        "cannot_retry",
        "This check cannot be tried again.",
    ),
    NotAwaitingConfirmationError: _NOT_WAITING,
    NotAwaitingApprovalError: _NOT_WAITING,
    DraftNotFoundError: (
        status.HTTP_409_CONFLICT,
        "email_changed",
        "The email has changed since you opened it.",
    ),
    InvalidFieldsError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "invalid_fields",
        "Every field needs a valid value, or must be marked as not on the certificate. "
        "An unconfirmed value must be changed or marked as compared.",
    ),
    RequirementsNotFoundError: (
        status.HTTP_409_CONFLICT,
        "no_requirements",
        "Your organization has no requirements to check a certificate against.",
    ),
    RequirementsChangedError: (
        status.HTTP_409_CONFLICT,
        "requirements_changed",
        "The requirements have changed since you opened them.",
    ),
    TooManyStreamsError: (
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "too_many_streams",
        "Too many live views are open.",
    ),
    SampleLimitError: (
        status.HTTP_429_TOO_MANY_REQUESTS,
        "sample_limit",
        f"You can check {SAMPLES_PER_DAY} samples a day.",
    ),
    UploadLimitError: (
        status.HTTP_429_TOO_MANY_REQUESTS,
        "upload_limit",
        f"You can upload {UPLOADS_PER_DAY} certificates a day.",
    ),
    UploadTooLargeError: (
        status.HTTP_413_CONTENT_TOO_LARGE,
        "file_too_large",
        f"The file is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB.",
    ),
    NotAPdfError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "not_a_pdf",
        "Choose a certificate in PDF format.",
    ),
    # FastAPI's own answer repeats the values that were sent.
    RequestValidationError: (
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "invalid_request",
        "Some of the values are missing or not valid.",
    ),
}


def add_error_handlers(app: FastAPI) -> None:
    for error in _ANSWERS:
        app.add_exception_handler(error, _answer)
    app.add_exception_handler(InvalidTokenError, _not_signed_in)
    app.add_exception_handler(KeysUnavailableError, _keys_unavailable)
    app.add_exception_handler(FileError, _file_error)
    app.add_exception_handler(psycopg.Error, _database_error)


def _answer(_request: Request, error: Exception) -> JSONResponse:
    return _response(*_ANSWERS[type(error)])


def _not_signed_in(_request: Request, _error: Exception) -> JSONResponse:
    response = _response(status.HTTP_401_UNAUTHORIZED, "not_signed_in", "Sign in to continue.")
    response.headers["WWW-Authenticate"] = "Bearer"
    return response


def _keys_unavailable(_request: Request, _error: Exception) -> JSONResponse:
    _logger.warning("signing_keys_unavailable")
    return _unavailable()


def _file_error(_request: Request, error: Exception) -> JSONResponse:
    if isinstance(error, FileError) and error.reason != FileProblem.UNAVAILABLE:
        # The file is gone, or it is not the one that was uploaded.
        return _response(
            status.HTTP_404_NOT_FOUND, error.reason, "The certificate's file cannot be shown."
        )
    # The storage client has logged why.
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
