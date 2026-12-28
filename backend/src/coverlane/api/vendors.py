import hashlib
from contextlib import suppress
from datetime import date, datetime
from typing import Annotated
from uuid import UUID, uuid4

import psycopg
from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, Field

from coverlane.api.caller import (
    Caller,
    CanBreak,
    CertificateStorage,
    CurrentOrganization,
    Guest,
    Pool,
    Today,
    UploadsPerDay,
    UserWithAccount,
)
from coverlane.api.checks import CheckResponse
from coverlane.api.errors import SIGNED_IN_ERRORS, BreakItOffError, error_responses
from coverlane.api.texts import EmailAddress, Name
from coverlane.api.uploads import UPLOAD_SCHEMA, UploadedPdf
from coverlane.application.checks import (
    NewCheck,
    get_check,
    latest_checks,
    start_check,
)
from coverlane.application.deletion import delete_vendor, delete_with_files
from coverlane.application.faults import Fault
from coverlane.application.limits import find_uploads, require_sample_left, require_upload_left
from coverlane.application.results import CheckInHistory, latest_results, vendor_history
from coverlane.application.samples import SAMPLE_DATE, Sample, sample_pdf
from coverlane.application.storage import FileError
from coverlane.application.vendors import (
    Vendor,
    add_vendor,
    get_vendor,
    list_vendors,
    update_vendor,
)
from coverlane.domain.rules import Rule
from coverlane.domain.standing import Standing
from coverlane.infrastructure.database import organization_transaction

router = APIRouter(prefix="/vendors", tags=["vendors"], responses=SIGNED_IN_ERRORS)


class VendorDetails(BaseModel):
    name: Name
    contact_email: EmailAddress


class VendorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    contact_email: str


class ResultResponse(BaseModel):
    """How the vendor stands today, from its newest check whose fields were confirmed."""

    model_config = ConfigDict(from_attributes=True)

    check_id: UUID
    as_of: date
    standing: Standing
    # Why, in sentences. Empty if no issues were found.
    reasons: list[str]
    # Set if it is about a sample and not about the vendor's own certificate.
    sample: Sample | None


class ListedVendor(VendorResponse):
    latest_check: CheckResponse | None
    # From an earlier check if the latest one has no result yet.
    latest_result: ResultResponse | None


class SampleChoice(BaseModel):
    sample: Sample
    # Breaks the check once, on purpose (ADR 20).
    fault: Fault | None = None


class VendorListResponse(BaseModel):
    vendors: list[ListedVendor]


class IssueResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rule: Rule
    reason: str


class ChangesResponse(BaseModel):
    """Compared with the check whose certificate this one corrects."""

    since_check_id: UUID
    since_as_of: date
    # The two checks had different requirements, so not every change comes from the certificate.
    requirements_changed: bool
    fixed: list[Rule]
    still_open: list[Rule]
    new: list[Rule]


class CheckInHistoryResponse(CheckResponse):
    # Null until a person has confirmed the fields and the rules have run.
    issues: list[IssueResponse] | None
    changes: ChangesResponse | None


class UploadsResponse(BaseModel):
    """What the user can still upload today, counted for all vendors together."""

    model_config = ConfigDict(from_attributes=True)

    limit: int
    left: int
    again_at: datetime


class VendorWithChecks(VendorResponse):
    latest_result: ResultResponse | None
    # Newest first.
    checks: list[CheckInHistoryResponse]
    # Null for guests of the demo, who cannot upload.
    uploads: UploadsResponse | None


@router.get("", operation_id="listVendors")
def get_vendors(
    organization_id: CurrentOrganization, pool: Pool, today: Today
) -> VendorListResponse:
    with organization_transaction(pool, organization_id) as connection:
        vendors = list_vendors(connection, organization_id)
        checks = latest_checks(connection, organization_id)
        results = latest_results(connection, organization_id, today)
    return VendorListResponse(
        vendors=[
            ListedVendor(
                id=vendor.id,
                name=vendor.name,
                contact_email=vendor.contact_email,
                latest_check=(
                    CheckResponse.model_validate(checks[vendor.id]) if vendor.id in checks else None
                ),
                latest_result=(
                    ResultResponse.model_validate(results[vendor.id])
                    if vendor.id in results
                    else None
                ),
            )
            for vendor in vendors
        ]
    )


@router.post("", operation_id="addVendor", status_code=status.HTTP_201_CREATED)
def post_vendor(
    organization_id: CurrentOrganization, pool: Pool, details: VendorDetails
) -> VendorResponse:
    with organization_transaction(pool, organization_id) as connection:
        vendor = add_vendor(
            connection, organization_id, name=details.name, contact_email=details.contact_email
        )
    return VendorResponse.model_validate(vendor)


@router.get(
    "/{vendor_id}", operation_id="getVendor", responses=error_responses(status.HTTP_404_NOT_FOUND)
)
def get_vendor_with_checks(
    organization_id: CurrentOrganization,
    caller: Caller,
    pool: Pool,
    today: Today,
    uploads_per_day: UploadsPerDay,
    vendor_id: UUID,
) -> VendorWithChecks:
    with organization_transaction(pool, organization_id) as connection:
        vendor = get_vendor(connection, organization_id, vendor_id)
        history = vendor_history(connection, organization_id, vendor_id)
        result = latest_results(connection, organization_id, today, vendor_id).get(vendor_id)
        uploads = (
            None
            if caller.is_guest
            else find_uploads(connection, organization_id, caller.id, uploads_per_day)
        )
    return VendorWithChecks(
        id=vendor.id,
        name=vendor.name,
        contact_email=vendor.contact_email,
        latest_result=ResultResponse.model_validate(result) if result else None,
        checks=[_check_in_history(item) for item in history],
        uploads=UploadsResponse.model_validate(uploads) if uploads else None,
    )


def _check_in_history(item: CheckInHistory) -> CheckInHistoryResponse:
    changes = None
    if item.changes:
        since, change = item.changes.check, item.changes.changes
        changes = ChangesResponse(
            since_check_id=since.id,
            since_as_of=since.as_of,
            requirements_changed=item.changes.requirements_changed,
            fixed=change.fixed,
            still_open=change.still_open,
            new=change.new,
        )
    return CheckInHistoryResponse(
        **CheckResponse.model_validate(item.check).model_dump(),
        issues=(
            None
            if item.issues is None
            else [IssueResponse.model_validate(issue) for issue in item.issues]
        ),
        changes=changes,
    )


@router.put(
    "/{vendor_id}",
    operation_id="updateVendor",
    responses=error_responses(status.HTTP_404_NOT_FOUND),
)
def put_vendor(
    organization_id: CurrentOrganization, pool: Pool, vendor_id: UUID, details: VendorDetails
) -> VendorResponse:
    vendor = Vendor(vendor_id, details.name, details.contact_email)
    with organization_transaction(pool, organization_id) as connection:
        update_vendor(connection, organization_id, vendor)
    return VendorResponse.model_validate(vendor)


@router.delete(
    "/{vendor_id}",
    operation_id="deleteVendor",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT),
)
def remove_vendor(
    organization_id: CurrentOrganization,
    pool: Pool,
    storage: CertificateStorage,
    vendor_id: UUID,
) -> None:
    """Delete a vendor with its checks, files and emails, for good."""

    def delete(deleted_files: list[str]) -> list[str]:
        with organization_transaction(pool, organization_id) as connection:
            return delete_vendor(connection, vendor_id, deleted_files)

    delete_with_files(delete, storage)


@router.post(
    "/{vendor_id}/certificates",
    operation_id="uploadCertificate",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        status.HTTP_404_NOT_FOUND,
        status.HTTP_409_CONFLICT,
        status.HTTP_413_CONTENT_TOO_LARGE,
        status.HTTP_429_TOO_MANY_REQUESTS,
    ),
    openapi_extra=UPLOAD_SCHEMA,
)
def post_certificate(
    organization_id: CurrentOrganization,
    user_id: UserWithAccount,
    pool: Pool,
    storage: CertificateStorage,
    today: Today,
    uploads_per_day: UploadsPerDay,
    vendor_id: UUID,
    # The range only catches typing mistakes.
    as_of: Annotated[date, Field(ge=date(2000, 1, 1), le=date(2099, 12, 31))],
    data: UploadedPdf,
) -> CheckResponse:
    """Save a certificate and start checking it against the requirements on a date."""
    with organization_transaction(pool, organization_id) as connection:
        get_vendor(connection, organization_id, vendor_id)
        # Checked again below. Here, a refused file is not even stored.
        require_upload_left(connection, organization_id, user_id, uploads_per_day)

    # The storage key can reach every organization's files, so nothing here is from the caller.
    path = f"{organization_id}/{uuid4()}.pdf"
    storage.save(path, data)
    try:
        with organization_transaction(pool, organization_id) as connection:
            require_upload_left(connection, organization_id, user_id, uploads_per_day)
            check_run_id = start_check(
                connection,
                organization_id,
                NewCheck(
                    vendor_id=vendor_id,
                    storage_path=path,
                    sha256=hashlib.sha256(data).hexdigest(),
                    as_of=as_of,
                    actor=str(user_id),
                    previous_run_id=_previous_run(
                        connection, organization_id, vendor_id, today, is_sample=False
                    ),
                ),
            )
            check = get_check(connection, organization_id, check_run_id)
    except psycopg.OperationalError:
        # The connection may have been lost after the check was saved, so its file must stay.
        raise
    except Exception:
        with suppress(FileError):
            storage.delete(path)
        raise
    return CheckResponse.model_validate(check)


@router.post(
    "/{vendor_id}/samples",
    operation_id="checkSample",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(
        status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT, status.HTTP_429_TOO_MANY_REQUESTS
    ),
)
def post_sample(
    organization_id: CurrentOrganization,
    user_id: Guest,
    pool: Pool,
    today: Today,
    vendor_id: UUID,
    choice: SampleChoice,
    can_break: CanBreak,
) -> CheckResponse:
    """Start checking a sample certificate in the demo, always for the same date and without the
    LLM."""
    if choice.fault and not can_break:
        raise BreakItOffError
    with organization_transaction(pool, organization_id) as connection:
        require_sample_left(connection, organization_id, user_id)
        check_run_id = start_check(
            connection,
            organization_id,
            NewCheck(
                vendor_id=vendor_id,
                storage_path=None,
                sample=choice.sample,
                fault=choice.fault,
                sha256=hashlib.sha256(sample_pdf(choice.sample)).hexdigest(),
                as_of=SAMPLE_DATE,
                actor=str(user_id),
                previous_run_id=_previous_run(
                    connection, organization_id, vendor_id, today, is_sample=True
                ),
            ),
        )
        return CheckResponse.model_validate(get_check(connection, organization_id, check_run_id))


def _previous_run(
    connection: psycopg.Connection,
    organization_id: UUID,
    vendor_id: UUID,
    today: date,
    *,
    is_sample: bool,
) -> UUID | None:
    """Return the check that this one follows. A sample never corrects a real certificate."""
    # Even if nobody has decided on its email yet.
    earlier = latest_results(
        connection, organization_id, today, vendor_id, of_samples=is_sample
    ).get(vendor_id)
    return earlier.check_id if earlier else None
