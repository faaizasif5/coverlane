from fastapi import APIRouter, status
from pydantic import BaseModel

from coverlane.api.caller import CurrentOrganization, Pool
from coverlane.api.errors import ErrorResponse
from coverlane.application.members import organization_name
from coverlane.infrastructure.database import organization_transaction

router = APIRouter(
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
    }
)


class OrganizationResponse(BaseModel):
    name: str


@router.get("/organization", operation_id="getOrganization")
def get_organization(organization_id: CurrentOrganization, pool: Pool) -> OrganizationResponse:
    """Return the caller's organization."""
    with organization_transaction(pool, organization_id) as connection:
        return OrganizationResponse(name=organization_name(connection, organization_id))
