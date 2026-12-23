"""A new user creates their own organization, and only their own."""

from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import psycopg
import pytest
from api_client import signed_in
from fastapi.testclient import TestClient
from psycopg import errors
from psycopg_pool import ConnectionPool
from tenants import Tenant

from coverlane.infrastructure.database import create_pool, organization_transaction
from tests.auth_server import AuthServer

NAME = "Example Harbor Builders Inc."
CREATE = "SELECT app.create_workspace(%s)"


def organizations(admin: psycopg.Connection) -> list[tuple[str]]:
    return admin.execute("SELECT name FROM app.organizations ORDER BY name").fetchall()


def test_a_new_user_gets_an_organization_with_sample_requirements(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer
) -> None:
    user_id = uuid4()

    response = client.post(
        "/organization", json={"name": f"  {NAME} "}, headers=signed_in(auth, user_id)
    )

    assert response.status_code == 201
    assert response.json() == {"name": NAME}
    assert client.get("/organization", headers=signed_in(auth, user_id)).json() == {"name": NAME}
    assert admin.execute(
        """
        SELECT member.user_id, version, general_liability_each_occurrence,
               general_liability_aggregate, auto_liability, additional_insured
        FROM app.organization_members AS member JOIN app.requirement_sets USING (organization_id)
        """
    ).fetchall() == [(user_id, 1, 1_000_000, 2_000_000, 1_000_000, True)]


def test_a_user_cannot_have_a_second_organization(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer, tenant: Tenant
) -> None:
    before = organizations(admin)

    response = client.post(
        "/organization", json={"name": NAME}, headers=signed_in(auth, tenant.user_id)
    )

    assert response.status_code == 409
    assert response.json()["code"] == "already_has_organization"
    assert organizations(admin) == before


def test_two_requests_at_once_create_one_organization(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer
) -> None:
    headers = signed_in(auth, uuid4())

    def create(name: str) -> int:
        return client.post("/organization", json={"name": name}, headers=headers).status_code

    with ThreadPoolExecutor() as threads:
        statuses = list(threads.map(create, ["One", "Two", "Three", "Four"]))

    assert sorted(statuses) == [201, 409, 409, 409]
    assert len(organizations(admin)) == 1


@pytest.mark.parametrize("name", ["", "   ", "\u200b", "\u200b\u2060", "a\nb", "a\x00", "x" * 201])
def test_the_name_must_be_readable(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer, name: str
) -> None:
    response = client.post("/organization", json={"name": name}, headers=signed_in(auth, uuid4()))

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_request"
    assert organizations(admin) == []


def test_the_request_cannot_name_another_user(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer
) -> None:
    user_id, other = uuid4(), uuid4()

    client.post(
        "/organization",
        json={"name": NAME, "user_id": str(other)},
        params={"user_id": str(other)},
        headers=signed_in(auth, user_id),
    )

    members = admin.execute("SELECT user_id FROM app.organization_members").fetchall()
    assert members == [(user_id,)]


def test_renaming_changes_only_the_callers_organization(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer, tenant: Tenant
) -> None:
    client.post("/organization", json={"name": "Theirs"}, headers=signed_in(auth, uuid4()))

    response = client.put(
        "/organization", json={"name": NAME}, headers=signed_in(auth, tenant.user_id)
    )

    assert response.status_code == 200
    assert response.json() == {"name": NAME}
    assert organizations(admin) == [(NAME,), ("Theirs",)]


def test_without_a_user_the_database_creates_nothing(
    admin: psycopg.Connection, api_url: str
) -> None:
    with (
        create_pool(api_url, max_size=1) as pool,
        pytest.raises(errors.InsufficientPrivilege),
        pool.connection() as connection,
    ):
        connection.execute(CREATE, [NAME])

    assert organizations(admin) == []


def test_the_worker_cannot_create_an_organization(
    worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    with (
        pytest.raises(errors.InsufficientPrivilege),
        organization_transaction(worker_pool, tenant.organization_id) as connection,
    ):
        connection.execute(CREATE, [NAME])


@pytest.mark.parametrize(
    "query",
    [
        "INSERT INTO app.organizations (name) VALUES ('Example')",
        "INSERT INTO app.organization_members (user_id, organization_id) VALUES (%s, %s)",
    ],
)
def test_the_api_cannot_add_them_without_the_function(
    api_url: str, tenant: Tenant, query: str
) -> None:
    values: list[UUID] = [uuid4(), tenant.organization_id] if "%s" in query else []
    with (
        create_pool(api_url, max_size=1) as pool,
        pytest.raises(errors.InsufficientPrivilege),
        organization_transaction(pool, tenant.organization_id) as connection,
    ):
        connection.execute(query.encode(), values)
