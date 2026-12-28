from collections.abc import Generator, Iterable
from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

import psycopg
import structlog
from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, ConfigDict, Field

from coverlane.api.caller import (
    CanBreak,
    CertificateStorage,
    CurrentOrganization,
    CurrentUser,
    Pool,
)
from coverlane.api.errors import SIGNED_IN_ERRORS, error_responses
from coverlane.api.run_streams import RunStreams
from coverlane.api.texts import EmailAddress, EmailBody, Subject
from coverlane.application.approvals import Decision, FinalEmail, decide
from coverlane.application.audit import SYSTEM
from coverlane.application.checks import get_check, retry_check
from coverlane.application.faults import Fault
from coverlane.application.fields import (
    InvalidFieldsError,
    confirm_fields,
    find_certificate,
    read_file,
)
from coverlane.application.review import get_review
from coverlane.application.runs import Run, get_run
from coverlane.application.samples import Sample
from coverlane.domain.certificate import FieldName, FieldStatus, FieldValue, read_typed_value
from coverlane.domain.rules import Outcome, Rule
from coverlane.infrastructure.database import organization_transaction

_logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/checks", tags=["checks"], responses=SIGNED_IN_ERRORS)

CheckStatus = Literal["queued", "awaiting_confirmation", "awaiting_approval", "completed", "failed"]


class _Response(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CheckResponse(_Response):
    id: UUID
    status: CheckStatus
    # A fixed code, only for a failed check. Without one, the reason is not known.
    failure_reason: str | None
    can_retry: bool
    as_of: date
    created_at: datetime
    # Set if this checks a sample, for which the LLM's replies were saved earlier.
    sample: Sample | None
    # Set if the check was broken on purpose (ADR 20).
    fault: Fault | None


class CheckedVendor(_Response):
    id: UUID
    name: str


class BoxResponse(_Response):
    """In points, from the top left corner of the page as a viewer shows it."""

    left: float
    top: float
    right: float
    bottom: float


class EvidenceResponse(_Response):
    page: int
    box: BoxResponse
    quote: str


class FieldResponse(_Response):
    """Values are texts: dates as YYYY-MM-DD, limits in whole dollars, answers as yes or no."""

    name: FieldName
    status: FieldStatus
    value: str | None
    evidence: EvidenceResponse | None
    confirmed_value: str | None


class RemarksResponse(_Response):
    """Text with a date or an amount that nothing explains, for one question to the person."""

    places: list[EvidenceResponse]
    # If the text changes no policy, an unconfirmed one of these counts as found, and an unclear
    # one as missing.
    fields: list[FieldName]


class FindingResponse(_Response):
    rule: Rule
    outcome: Outcome
    reason: str
    fields: list[FieldName]


class EmailResponse(_Response):
    id: UUID
    recipient: str
    subject: str
    body: str
    written_by: Literal["llm", "saved", "standard", "person"]
    decision: Decision | None
    decided_at: datetime | None
    sent_at: datetime | None


class ReviewResponse(CheckResponse):
    # Whether another check like this one can be broken on purpose.
    can_break: bool
    vendor: CheckedVendor
    # Every field, or none until the certificate has been read.
    fields: list[FieldResponse]
    remarks: RemarksResponse | None
    # Its picture would have helped, but could not be used. So the app may have missed values.
    read_without_picture: bool
    confirmed_at: datetime | None
    findings: list[FindingResponse]
    email: EmailResponse | None


class StepResponse(BaseModel):
    """Never says which user acted, or anything from the certificate."""

    # A fixed code, such as fields_confirmed. New ones can be added.
    action: str
    by: Literal["coverlane", "you", "another_person"]
    at: datetime


class RunResponse(CheckResponse):
    vendor: CheckedVendor
    # Oldest first.
    steps: list[StepResponse]
    corrected_fields: int
    # Null until the rules have run.
    has_issues: bool | None
    # How many messages of this check are in the test inbox.
    inbox_messages: int
    # Whether another check like this one can be broken on purpose.
    can_break: bool


class Confirmation(BaseModel):
    # Every field, written as in FieldResponse. Without a value, it must be in the list below.
    values: dict[FieldName, str | None]
    not_on_certificate: list[FieldName]
    # Every unconfirmed value that stays as it is, because the person compared it.
    compared: list[FieldName] = []
    # Whether the person says that the remarks are about something else. Then the fields that wait
    # only for them need no answer of their own above.
    remarks_change_nothing: bool = False


class Approval(BaseModel):
    decision: Literal["approved"]
    email_draft_id: UUID
    # What the person saw. If it differs from the draft, it is saved as a new version.
    recipient: EmailAddress
    subject: Subject
    body: EmailBody


class Rejection(BaseModel):
    decision: Literal["rejected"]
    email_draft_id: UUID


@router.get(
    "/{check_id}", operation_id="getCheck", responses=error_responses(status.HTTP_404_NOT_FOUND)
)
def get_check_review(
    organization_id: CurrentOrganization, pool: Pool, check_id: UUID, can_break: CanBreak
) -> ReviewResponse:
    with organization_transaction(pool, organization_id) as connection:
        review = get_review(connection, organization_id, check_id)
    return ReviewResponse(
        **CheckResponse.model_validate(review.check).model_dump(),
        can_break=can_break and review.check.sample is not None,
        vendor=CheckedVendor.model_validate(review.vendor),
        fields=[FieldResponse.model_validate(field) for field in review.fields],
        remarks=RemarksResponse.model_validate(review.remarks) if review.remarks else None,
        read_without_picture=review.read_without_picture,
        confirmed_at=review.confirmed_at,
        findings=[FindingResponse.model_validate(finding) for finding in review.findings],
        email=EmailResponse.model_validate(review.email) if review.email else None,
    )


@router.get(
    "/{check_id}/certificate",
    operation_id="getCertificate",
    response_class=Response,
    responses={
        status.HTTP_200_OK: {
            "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}
        },
        **error_responses(status.HTTP_404_NOT_FOUND),
    },
)
def get_certificate(
    organization_id: CurrentOrganization, pool: Pool, storage: CertificateStorage, check_id: UUID
) -> Response:
    with organization_transaction(pool, organization_id) as connection:
        file = find_certificate(connection, organization_id, check_id)
    # No transaction is open here, because Storage can be slow.
    return Response(
        read_file(storage, file),
        media_type="application/pdf",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.get(
    "/{check_id}/run", operation_id="getRun", responses=error_responses(status.HTTP_404_NOT_FOUND)
)
def get_check_run(
    organization_id: CurrentOrganization,
    user_id: CurrentUser,
    pool: Pool,
    check_id: UUID,
    can_break: CanBreak,
) -> RunResponse:
    with organization_transaction(pool, organization_id, is_snapshot=True) as connection:
        run = get_run(connection, organization_id, check_id)
    return _run_response(run, user_id, can_break=can_break)


def _run_streams(request: Request) -> RunStreams:
    return request.app.state.run_streams


def _require_check(organization_id: CurrentOrganization, pool: Pool, check_id: UUID) -> None:
    """Refuse before the stream starts, because its status can no longer change after that."""
    with organization_transaction(pool, organization_id) as connection:
        get_check(connection, organization_id, check_id)


def _reserved_stream(
    streams: Annotated[RunStreams, Depends(_run_streams)],
    # Only for its order: a refused request takes no stream.
    _check: Annotated[None, Depends(_require_check)],
) -> Generator[RunStreams]:
    for _ in streams.reserve():
        yield streams


@router.get(
    "/{check_id}/run/events",
    operation_id="watchRun",
    response_class=EventSourceResponse,
    responses=error_responses(status.HTTP_404_NOT_FOUND),
)
def watch_run(
    organization_id: CurrentOrganization,
    user_id: CurrentUser,
    pool: Pool,
    check_id: UUID,
    can_break: CanBreak,
    streams: Annotated[RunStreams, Depends(_reserved_stream)],
) -> Iterable[ServerSentEvent]:
    """Send the whole run, as in getRun, now and whenever it changes, until it has finished."""
    last = None
    for _ in streams.ticks():
        try:
            with organization_transaction(pool, organization_id, is_snapshot=True) as connection:
                run = get_run(connection, organization_id, check_id)
        except psycopg.Error as error:
            # The driver's message can include customer data. The browser connects again.
            _logger.warning("run_stream_lost", error_type=type(error).__name__)
            return
        if run == last:
            # Without anything to send, a closed browser would not be noticed.
            yield ServerSentEvent(comment="no change")
            continue
        last = run
        yield ServerSentEvent(data=_run_response(run, user_id, can_break=can_break))
        if run.check.status in ("completed", "failed"):
            return


def _run_response(run: Run, user_id: UUID, *, can_break: bool) -> RunResponse:
    def by(actor: str) -> Literal["coverlane", "you", "another_person"]:
        if actor == SYSTEM:
            return "coverlane"
        return "you" if actor == str(user_id) else "another_person"

    return RunResponse(
        **CheckResponse.model_validate(run.check).model_dump(),
        vendor=CheckedVendor.model_validate(run.vendor),
        steps=[
            StepResponse(action=step.action, by=by(step.actor), at=step.at) for step in run.steps
        ],
        corrected_fields=run.corrected_fields,
        has_issues=run.has_issues,
        inbox_messages=run.inbox_messages,
        can_break=can_break and run.check.sample is not None,
    )


@router.post(
    "/{check_id}/confirmation",
    operation_id="confirmFields",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT),
)
def post_confirmation(
    organization_id: CurrentOrganization,
    user_id: CurrentUser,
    pool: Pool,
    check_id: UUID,
    confirmation: Confirmation,
) -> None:
    values = _confirmed_values(confirmation)
    with organization_transaction(pool, organization_id) as connection:
        get_check(connection, organization_id, check_id)
        confirm_fields(
            connection,
            organization_id,
            check_id,
            values,
            compared=set(confirmation.compared),
            remarks_change_nothing=confirmation.remarks_change_nothing,
            actor=str(user_id),
        )


def _confirmed_values(confirmation: Confirmation) -> dict[FieldName, FieldValue | None]:
    values: dict[FieldName, FieldValue | None] = {}
    for name, text in confirmation.values.items():
        values[name] = None if text is None else read_typed_value(name, text.strip())
        if text is not None and values[name] is None:
            raise InvalidFieldsError
    # So a value that was only overlooked is never taken as missing.
    empty = {name for name, value in values.items() if value is None}
    if empty != set(confirmation.not_on_certificate):
        raise InvalidFieldsError
    return values


@router.post(
    "/{check_id}/decision",
    operation_id="decideOnEmail",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT),
)
def post_decision(
    organization_id: CurrentOrganization,
    user_id: CurrentUser,
    pool: Pool,
    check_id: UUID,
    choice: Annotated[Approval | Rejection, Field(discriminator="decision")],
) -> None:
    final = (
        FinalEmail(choice.recipient, choice.subject, choice.body)
        if isinstance(choice, Approval)
        else None
    )
    with organization_transaction(pool, organization_id) as connection:
        get_check(connection, organization_id, check_id)
        decide(
            connection,
            organization_id,
            check_id,
            choice.email_draft_id,
            decision=Decision(choice.decision),
            actor=str(user_id),
            final=final,
        )


@router.post(
    "/{check_id}/retry",
    operation_id="retryCheck",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT),
)
def post_retry(
    organization_id: CurrentOrganization, user_id: CurrentUser, pool: Pool, check_id: UUID
) -> None:
    with organization_transaction(pool, organization_id) as connection:
        retry_check(connection, organization_id, check_id, actor=str(user_id))
