"""The API finds a user's organization before it can set one, so users are kept apart by user ID."""

from collections.abc import Iterator
from uuid import uuid4

import psycopg
import pytest
from psycopg_pool import ConnectionPool
from tenants import Tenant, create_tenant

from coverlane.application.members import find_organization
from coverlane.infrastructure.database import (
    create_pool,
    organization_transaction,
    user_transaction,
)

ALL_MEMBERS = "SELECT user_id FROM app.organization_members"


@pytest.fixture
def pool(api_url: str) -> Iterator[ConnectionPool]:
    """One connection, so every transaction reuses it."""
    with create_pool(api_url, max_size=1) as pool:
        yield pool


@pytest.fixture
def ours(admin: psycopg.Connection) -> Tenant:
    return create_tenant(admin, "Ours")


@pytest.fixture
def theirs(admin: psycopg.Connection) -> Tenant:
    return create_tenant(admin, "Theirs")


def test_each_user_finds_only_their_own_organization(
    pool: ConnectionPool, ours: Tenant, theirs: Tenant
) -> None:
    for tenant in (ours, theirs):
        with user_transaction(pool, tenant.user_id) as connection:
            assert find_organization(connection, tenant.user_id) == tenant.organization_id
            assert connection.execute(ALL_MEMBERS).fetchall() == [(tenant.user_id,)]


@pytest.mark.usefixtures("ours")
def test_a_user_without_an_organization_finds_none(pool: ConnectionPool) -> None:
    stranger = uuid4()

    with user_transaction(pool, stranger) as connection:
        assert find_organization(connection, stranger) is None


def test_asking_for_another_user_finds_nothing(
    pool: ConnectionPool, ours: Tenant, theirs: Tenant
) -> None:
    with user_transaction(pool, ours.user_id) as connection:
        assert find_organization(connection, theirs.user_id) is None


def test_a_reused_connection_forgets_the_user(pool: ConnectionPool, ours: Tenant) -> None:
    with user_transaction(pool, ours.user_id):
        pass

    with pool.connection() as connection:
        assert connection.execute(ALL_MEMBERS).fetchall() == []
    with organization_transaction(pool, ours.organization_id) as connection:
        assert connection.execute(ALL_MEMBERS).fetchall() == []


def test_a_known_user_alone_gives_no_access_to_an_organization(
    pool: ConnectionPool, ours: Tenant
) -> None:
    with user_transaction(pool, ours.user_id) as connection:
        assert connection.execute("SELECT id FROM app.organizations").fetchall() == []
        assert connection.execute("SELECT id FROM app.vendors").fetchall() == []
