from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, ConfigDict, Field

from coverlane.api.caller import CertificateStorage, CurrentOrganization, CurrentUser, Pool
from coverlane.api.errors import SIGNED_IN_ERRORS, error_responses
from coverlane.api.texts import EmailAddress, EmailBody, Subject
from coverlane.application.approvals import Decision, FinalEmail, decide
from coverlane.application.checks import get_check, retry_check
from coverlane.application.fields import (
    InvalidFieldsError,
    confirm_fields,
    find_certificate,
    read_file,
)
from coverlane.application.review import get_review
from coverlane.domain.certificate import FieldName, FieldStatus, FieldValue, read_typed_value
from coverlane.domain.rules import Outcome, Rule
from coverlane.infrastructure.database import organization_transaction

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
    written_by: Literal["llm", "standard", "person"]
    decision: Decision | None
    decided_at: datetime | None
    sent_at: datetime | None


class ReviewResponse(CheckResponse):
    vendor: CheckedVendor
    # Every field, or none until the certificate has been read.
    fields: list[FieldResponse]
    confirmed_at: datetime | None
    findings: list[FindingResponse]
    email: EmailResponse | None


class Confirmation(BaseModel):
    # Every field, written as in FieldResponse. Without a value, it must be in the list below.
    values: dict[FieldName, str | None]
    not_on_certificate: list[FieldName]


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
    organization_id: CurrentOrganization, pool: Pool, check_id: UUID
) -> ReviewResponse:
    with organization_transaction(pool, organization_id) as connection:
        review = get_review(connection, organization_id, check_id)
    return ReviewResponse(
        **CheckResponse.model_validate(review.check).model_dump(),
        vendor=CheckedVendor.model_validate(review.vendor),
        fields=[FieldResponse.model_validate(field) for field in review.fields],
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
        confirm_fields(connection, organization_id, check_id, values, actor=str(user_id))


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
