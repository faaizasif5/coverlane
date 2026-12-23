from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

CheckStatus = Literal["queued", "awaiting_confirmation", "awaiting_approval", "completed", "failed"]


class CheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    status: CheckStatus
    # A fixed code, only for a failed check. Without one, the reason is not known.
    failure_reason: str | None
    as_of: date
    created_at: datetime
