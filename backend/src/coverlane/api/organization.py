from datetime import datetime

import structlog
from fastapi import APIRouter, status
from pydantic import BaseModel

from coverlane.api.caller import (
    CertificateStorage,
    CurrentOrganization,
    Pool,
    UserWithAccount,
)
from coverlane.api.errors import SIGNED_IN_ERRORS, error_responses
from coverlane.api.texts import Name
from coverlane.application.deletion import delete_with_files, delete_workspace
from coverlane.application.members import (
    create_organization,
    get_organization,
    rename_organization,
)
from coverlane.infrastructure.database import organization_transaction, user_transaction

_logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/organization", tags=["organization"], responses=SIGNED_IN_ERRORS)


class OrganizationDetails(BaseModel):
    name: Name


class OrganizationResponse(BaseModel):
    name: str


class CurrentOrganizationResponse(OrganizationResponse):
    # Only for a demo. Nobody can use it after that.
    demo_ends_at: datetime | None


@router.get("", operation_id="getOrganization")
def get_current_organization(
    organization_id: CurrentOrganization, pool: Pool
) -> CurrentOrganizationResponse:
    """Return the caller's organization."""
    with organization_transaction(pool, organization_id) as connection:
        organization = get_organization(connection, organization_id)
    return CurrentOrganizationResponse(name=organization.name, demo_ends_at=organization.ends_at)


@router.post(
    "",
    operation_id="createOrganization",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(status.HTTP_409_CONFLICT),
)
def post_organization(
    details: OrganizationDetails, user_id: UserWithAccount, pool: Pool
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


@router.delete(
    "",
    operation_id="deleteOrganization",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=error_responses(status.HTTP_409_CONFLICT),
)
def delete_organization(user_id: UserWithAccount, pool: Pool, storage: CertificateStorage) -> None:
    """Delete the caller's organization, its files and the caller's account, for good."""

    def delete(deleted_files: list[str]) -> list[str]:
        with user_transaction(pool, user_id) as connection:
            return delete_workspace(connection, deleted_files)

    delete_with_files(delete, storage)
    _logger.info("organization_deleted")
