"""What endpoints need: who is calling, the database and the files.

Endpoints never take an organization ID from the caller.
"""

from datetime import UTC, date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from psycopg_pool import ConnectionPool

from coverlane.api.errors import NoOrganizationError
from coverlane.application.members import find_organization
from coverlane.application.storage import Storage
from coverlane.infrastructure.access_tokens import AccessTokens, InvalidTokenError
from coverlane.infrastructure.database import user_transaction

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


def _current_user(
    access_tokens: Annotated[AccessTokens, Depends(_access_tokens)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> UUID:
    if credentials is None:
        raise InvalidTokenError
    return access_tokens.user_id(credentials.credentials)


CurrentUser = Annotated[UUID, Depends(_current_user)]


def _current_organization(pool: Pool, user_id: CurrentUser) -> UUID:
    with user_transaction(pool, user_id) as connection:
        organization_id = find_organization(connection, user_id)
    if organization_id is None:
        raise NoOrganizationError
    return organization_id


CurrentOrganization = Annotated[UUID, Depends(_current_organization)]
