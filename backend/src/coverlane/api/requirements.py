from typing import Annotated

from fastapi import APIRouter, status
from pydantic import BaseModel, Field

from coverlane.api.caller import CurrentOrganization, Pool
from coverlane.api.errors import SIGNED_IN_ERRORS, error_responses
from coverlane.application.requirements import (
    RequirementsVersion,
    change_requirements,
    current_requirements,
)
from coverlane.domain.rules import Requirements
from coverlane.infrastructure.database import organization_transaction

router = APIRouter(
    prefix="/requirements",
    tags=["requirements"],
    responses=SIGNED_IN_ERRORS | error_responses(status.HTTP_409_CONFLICT),
)

# Far above any real limit, and small enough for JavaScript to hold exactly.
Dollars = Annotated[int, Field(strict=True, ge=0, le=1_000_000_000)]


class RequirementsBody(BaseModel):
    """Limits are minimums in dollars."""

    general_liability_each_occurrence: Dollars
    general_liability_aggregate: Dollars
    auto_liability: Dollars
    additional_insured: Annotated[bool, Field(strict=True)]


class RequirementsChange(RequirementsBody):
    # The version the caller saw, so an old page cannot undo a newer change.
    based_on_version: int


class RequirementsResponse(RequirementsBody):
    version: int


@router.get("", operation_id="getRequirements")
def get_requirements(organization_id: CurrentOrganization, pool: Pool) -> RequirementsResponse:
    with organization_transaction(pool, organization_id) as connection:
        return _response(current_requirements(connection, organization_id))


@router.put("", operation_id="changeRequirements")
def put_requirements(
    change: RequirementsChange, organization_id: CurrentOrganization, pool: Pool
) -> RequirementsResponse:
    """Change what checks that start from now on require."""
    requirements = Requirements(**change.model_dump(exclude={"based_on_version"}))
    with organization_transaction(pool, organization_id) as connection:
        return _response(
            change_requirements(
                connection,
                organization_id,
                requirements,
                based_on_version=change.based_on_version,
            )
        )


def _response(saved: RequirementsVersion) -> RequirementsResponse:
    requirements = saved.requirements
    return RequirementsResponse(
        version=saved.version,
        general_liability_each_occurrence=requirements.general_liability_each_occurrence,
        general_liability_aggregate=requirements.general_liability_aggregate,
        auto_liability=requirements.auto_liability,
        additional_insured=requirements.additional_insured,
    )
