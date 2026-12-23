from datetime import date, datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict

from coverlane.api.caller import CurrentOrganization, CurrentUser, Pool
from coverlane.api.errors import SIGNED_IN_ERRORS, error_responses
from coverlane.application.checks import retry_check
from coverlane.infrastructure.database import organization_transaction

router = APIRouter(prefix="/checks", tags=["checks"], responses=SIGNED_IN_ERRORS)

CheckStatus = Literal["queued", "awaiting_confirmation", "awaiting_approval", "completed", "failed"]


class CheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: CheckStatus
    # A fixed code, only for a failed check. Without one, the reason is not known.
    failure_reason: str | None
    can_retry: bool
    as_of: date
    created_at: datetime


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
