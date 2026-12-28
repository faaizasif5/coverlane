"""What endpoints need: who is calling, the database and the files.

Endpoints never take an organization ID from the caller.
"""

from datetime import UTC, date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg_pool import ConnectionPool

from coverlane.api.errors import (
    DemoEndedError,
    GuestsOnlyError,
    NoOrganizationError,
    NotForGuestsError,
)
from coverlane.application.members import find_organization, has_ended
from coverlane.application.storage import Storage
from coverlane.infrastructure.access_tokens import AccessTokens, InvalidTokenError, TokenUser
from coverlane.infrastructure.database import set_organization, user_transaction

# Our own errors are used instead, so all responses look the same.
_bearer = HTTPBearer(auto_error=False, description="A Supabase Auth access token")


def _pool(request: Request) -> ConnectionPool:
    return request.app.state.pool


def _storage(request: Request) -> Storage:
    return request.app.state.storage


def _access_tokens(request: Request) -> AccessTokens:
    return request.app.state.access_tokens


def current_date() -> date:
    """Today in UTC. Tests replace it, because policies expire as time passes."""
    return datetime.now(UTC).date()


Pool = Annotated[ConnectionPool, Depends(_pool)]
Today = Annotated[date, Depends(current_date)]
CertificateStorage = Annotated[Storage, Depends(_storage)]


def _caller(
    access_tokens: Annotated[AccessTokens, Depends(_access_tokens)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> TokenUser:
    if credentials is None:
        raise InvalidTokenError
    return access_tokens.user(credentials.credentials)


Caller = Annotated[TokenUser, Depends(_caller)]


def _current_user(caller: Caller) -> UUID:
    return caller.id


def _user_with_account(caller: Caller) -> UUID:
    if caller.is_guest:
        raise NotForGuestsError
    return caller.id


def _guest(caller: Caller) -> UUID:
    if not caller.is_guest:
        raise GuestsOnlyError
    return caller.id


def _can_break(request: Request, caller: Caller) -> bool:
    return request.app.state.break_it_enabled and caller.is_guest


def _uploads_per_day(request: Request) -> int:
    return request.app.state.uploads_per_day


UploadsPerDay = Annotated[int, Depends(_uploads_per_day)]
CurrentUser = Annotated[UUID, Depends(_current_user)]
# Whether samples can be broken on purpose (ADR 20). That only makes sense in the demo.
CanBreak = Annotated[bool, Depends(_can_break)]
# For what guests of the demo may not do.
UserWithAccount = Annotated[UUID, Depends(_user_with_account)]
# For what only the demo has, such as samples (ADR 38).
Guest = Annotated[UUID, Depends(_guest)]


def _current_organization(pool: Pool, caller: Caller) -> UUID:
    with user_transaction(pool, caller.id) as connection:
        organization_id = find_organization(connection, caller.id)
        if organization_id is None:
            # A guest's demo is deleted a while after it ends.
            raise DemoEndedError if caller.is_guest else NoOrganizationError
        set_organization(connection, organization_id)
        if has_ended(connection, organization_id):
            raise DemoEndedError
    return organization_id


CurrentOrganization = Annotated[UUID, Depends(_current_organization)]
