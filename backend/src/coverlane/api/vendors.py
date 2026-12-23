from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, StringConstraints

from coverlane.api.caller import CurrentOrganization, Pool
from coverlane.api.checks import CheckResponse
from coverlane.api.errors import NOT_FOUND, SIGNED_IN_ERRORS
from coverlane.application.checks import latest_checks, vendor_checks
from coverlane.application.vendors import (
    Vendor,
    add_vendor,
    get_vendor,
    list_vendors,
    update_vendor,
)
from coverlane.infrastructure.database import organization_transaction

router = APIRouter(prefix="/vendors", tags=["vendors"], responses=SIGNED_IN_ERRORS)


class VendorDetails(BaseModel):
    # Control characters could change the meaning of an email or a log line.
    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, min_length=1, max_length=200, pattern=r"^[^\x00-\x1f\x7f]+$"
        ),
    ]
    # Exactly one address. Only sending an email could show that it exists.
    contact_email: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            max_length=254,
            pattern=r"^[^\s@,;<>\x00-\x1f\x7f]+@[^\s@,;<>\x00-\x1f\x7f]+\.[^\s@,;<>.\x00-\x1f\x7f]+$",
        ),
    ]


class VendorResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    contact_email: str


class ListedVendor(VendorResponse):
    latest_check: CheckResponse | None


class VendorListResponse(BaseModel):
    vendors: list[ListedVendor]


class VendorWithChecks(VendorResponse):
    # Newest first.
    checks: list[CheckResponse]


@router.get("", operation_id="listVendors")
def get_vendors(organization_id: CurrentOrganization, pool: Pool) -> VendorListResponse:
    with organization_transaction(pool, organization_id) as connection:
        vendors = list_vendors(connection, organization_id)
        checks = latest_checks(connection, organization_id)
    return VendorListResponse(
        vendors=[
            ListedVendor(
                id=vendor.id,
                name=vendor.name,
                contact_email=vendor.contact_email,
                latest_check=(
                    CheckResponse.model_validate(checks[vendor.id]) if vendor.id in checks else None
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


@router.get("/{vendor_id}", operation_id="getVendor", responses=NOT_FOUND)
def get_vendor_with_checks(
    organization_id: CurrentOrganization, pool: Pool, vendor_id: UUID
) -> VendorWithChecks:
    with organization_transaction(pool, organization_id) as connection:
        vendor = get_vendor(connection, organization_id, vendor_id)
        checks = vendor_checks(connection, organization_id, vendor_id)
    return VendorWithChecks(
        id=vendor.id,
        name=vendor.name,
        contact_email=vendor.contact_email,
        checks=[CheckResponse.model_validate(check) for check in checks],
    )


@router.put("/{vendor_id}", operation_id="updateVendor", responses=NOT_FOUND)
def put_vendor(
    organization_id: CurrentOrganization, pool: Pool, vendor_id: UUID, details: VendorDetails
) -> VendorResponse:
    vendor = Vendor(vendor_id, details.name, details.contact_email)
    with organization_transaction(pool, organization_id) as connection:
        update_vendor(connection, organization_id, vendor)
    return VendorResponse.model_validate(vendor)
