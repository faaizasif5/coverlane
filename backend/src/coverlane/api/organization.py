from fastapi import APIRouter, status
from pydantic import BaseModel

from coverlane.api.caller import CurrentOrganization, CurrentUser, Pool
from coverlane.api.errors import SIGNED_IN_ERRORS, error_responses
from coverlane.api.texts import Name
from coverlane.application.members import (
    create_organization,
    organization_name,
    rename_organization,
)
from coverlane.infrastructure.database import organization_transaction, user_transaction

router = APIRouter(prefix="/organization", tags=["organization"], responses=SIGNED_IN_ERRORS)


class OrganizationDetails(BaseModel):
    name: Name


class OrganizationResponse(BaseModel):
    name: str


@router.get("", operation_id="getOrganization")
def get_organization(organization_id: CurrentOrganization, pool: Pool) -> OrganizationResponse:
    """Return the caller's organization."""
    with organization_transaction(pool, organization_id) as connection:
        return OrganizationResponse(name=organization_name(connection, organization_id))


@router.post(
    "",
    operation_id="createOrganization",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(status.HTTP_409_CONFLICT),
)
def post_organization(
    details: OrganizationDetails, user_id: CurrentUser, pool: Pool
) -> OrganizationResponse:
    """Create an organization for a caller who has none."""
    with user_transaction(pool, user_id) as connection:
        create_organization(connection, details.name)
    return OrganizationResponse(name=details.name)


@router.put("", operation_id="renameOrganization")
def put_organization(
    details: OrganizationDetails, organization_id: CurrentOrganization, pool: Pool
) -> OrganizationResponse:
    with organization_transaction(pool, organization_id) as connection:
        rename_organization(connection, organization_id, details.name)
    return OrganizationResponse(name=details.name)
