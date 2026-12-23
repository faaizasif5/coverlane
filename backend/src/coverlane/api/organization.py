from fastapi import APIRouter
from pydantic import BaseModel

from coverlane.api.caller import CurrentOrganization, Pool
from coverlane.api.errors import SIGNED_IN_ERRORS
from coverlane.application.members import organization_name
from coverlane.infrastructure.database import organization_transaction

router = APIRouter(responses=SIGNED_IN_ERRORS)


class OrganizationResponse(BaseModel):
    name: str


@router.get("/organization", operation_id="getOrganization")
def get_organization(organization_id: CurrentOrganization, pool: Pool) -> OrganizationResponse:
    """Return the caller's organization."""
    with organization_transaction(pool, organization_id) as connection:
        return OrganizationResponse(name=organization_name(connection, organization_id))
