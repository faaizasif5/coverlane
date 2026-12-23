"""Reading and changing what an organization asks of its vendors."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from api_client import signed_in
from fastapi.testclient import TestClient
from tenants import Tenant, create_tenant

from coverlane.application.checks import NewCheck, start_check
from tests.auth_server import AuthServer

_AS_OF = date(2027, 1, 15)
FIRST = {
    "version": 1,
    "general_liability_each_occurrence": 1_000_000,
    "general_liability_aggregate": 2_000_000,
    "auto_liability": 1_000_000,
    "additional_insured": True,
}
CHANGED = {
    "general_liability_each_occurrence": 500_000,
    "general_liability_aggregate": 3_000_000,
    "auto_liability": 0,
    "additional_insured": False,
}


@pytest.fixture
def headers(auth: AuthServer, tenant: Tenant) -> dict[str, str]:
    return signed_in(auth, tenant.user_id)


def versions(admin: psycopg.Connection, tenant: Tenant) -> list[int]:
    rows = admin.execute(
        "SELECT version FROM app.requirement_sets WHERE organization_id = %s ORDER BY version",
        [tenant.organization_id],
    ).fetchall()
    return [version for (version,) in rows]


def test_a_change_is_a_new_version(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    assert client.get("/requirements", headers=headers).json() == FIRST

    saved = client.put("/requirements", json=CHANGED | {"based_on_version": 1}, headers=headers)

    assert saved.status_code == 200
    assert saved.json() == CHANGED | {"version": 2}
    assert client.get("/requirements", headers=headers).json() == saved.json()
    assert versions(admin, tenant) == [1, 2]


def test_saving_the_same_requirements_adds_no_version(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    same = {name: value for name, value in FIRST.items() if name != "version"}

    saved = client.put("/requirements", json=same | {"based_on_version": 1}, headers=headers)

    assert saved.json() == FIRST
    assert versions(admin, tenant) == [1]


def test_an_older_page_cannot_replace_newer_requirements(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    client.put("/requirements", json=CHANGED | {"based_on_version": 1}, headers=headers)

    for version in (1, 3):
        late = client.put(
            "/requirements",
            json=CHANGED | {"auto_liability": 5, "based_on_version": version},
            headers=headers,
        )
        assert late.status_code == 409
        assert late.json()["code"] == "requirements_changed"

    assert client.get("/requirements", headers=headers).json() == CHANGED | {"version": 2}
    assert versions(admin, tenant) == [1, 2]


def test_only_one_of_two_changes_at_once_is_saved(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    def save(limit: int) -> int:
        body = CHANGED | {"auto_liability": limit, "based_on_version": 1}
        return client.put("/requirements", json=body, headers=headers).status_code

    with ThreadPoolExecutor() as threads:
        statuses = list(threads.map(save, [10, 20, 30, 40]))

    assert sorted(statuses) == [200, 409, 409, 409]
    assert versions(admin, tenant) == [1, 2]


@pytest.mark.parametrize(
    "change",
    [
        {"auto_liability": -1},
        {"auto_liability": 1_000_000_001},
        {"auto_liability": 1.5},
        {"auto_liability": "1000000"},
        {"auto_liability": True},
        {"auto_liability": None},
        {"additional_insured": "yes"},
        {"based_on_version": None},
    ],
)
def test_invalid_requirements_are_refused(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    change: dict[str, Any],
) -> None:
    body = CHANGED | {"based_on_version": 1} | change

    response = client.put("/requirements", json=body, headers=headers)

    assert response.status_code == 422
    assert versions(admin, tenant) == [1]


def test_each_organization_has_its_own(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer, headers: dict[str, str]
) -> None:
    theirs = create_tenant(admin, "Theirs")

    client.put("/requirements", json=CHANGED | {"based_on_version": 1}, headers=headers)

    seen = client.get("/requirements", headers=signed_in(auth, theirs.user_id))
    assert seen.json() == FIRST
    assert versions(admin, theirs) == [1]


def test_a_change_applies_only_to_checks_that_start_later(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    def version_of(run_id: UUID) -> int:
        [(version,)] = admin.execute(
            """
            SELECT version FROM app.check_runs AS run
            JOIN app.requirement_sets AS requirements ON requirements.id = run.requirement_set_id
            WHERE run.id = %s
            """,
            [run_id],
        ).fetchall()
        return version

    def start() -> UUID:
        check = NewCheck(tenant.vendor_id, str(uuid4()), "b" * 64, _AS_OF, actor="test")
        return start_check(admin, tenant.organization_id, check)

    earlier = start()
    client.put("/requirements", json=CHANGED | {"based_on_version": 1}, headers=headers)
    later = start()

    assert (version_of(earlier), version_of(later)) == (1, 2)


def test_a_user_without_an_organization_gets_403(client: TestClient, auth: AuthServer) -> None:
    stranger = signed_in(auth, uuid4())

    assert client.get("/requirements", headers=stranger).status_code == 403
    body = CHANGED | {"based_on_version": 1}
    assert client.put("/requirements", json=body, headers=stranger).status_code == 403
