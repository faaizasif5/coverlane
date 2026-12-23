from uuid import UUID

from fastapi import APIRouter, Request, status
from pydantic import BaseModel

from coverlane.api.caller import Caller, Pool
from coverlane.api.errors import (
    SIGNED_IN_ERRORS,
    DemoOffError,
    GuestsOnlyError,
    error_responses,
)
from coverlane.application.demos import create_demo
from coverlane.infrastructure.database import user_transaction

router = APIRouter(prefix="/demo", tags=["demo"], responses=SIGNED_IN_ERRORS)


class DemoResponse(BaseModel):
    vendor_id: UUID


@router.post(
    "",
    operation_id="openDemo",
    status_code=status.HTTP_201_CREATED,
    responses=error_responses(status.HTTP_409_CONFLICT),
)
def post_demo(request: Request, caller: Caller, pool: Pool) -> DemoResponse:
    """Create a workspace with sample data for a guest. It ends after 24 hours."""
    if not request.app.state.demo_enabled:
        raise DemoOffError
    if not caller.is_guest:
        raise GuestsOnlyError
    with user_transaction(pool, caller.id) as connection:
        return DemoResponse(vendor_id=create_demo(connection))
