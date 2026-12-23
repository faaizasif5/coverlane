"""Adding, editing and listing vendors through the API."""

from uuid import uuid4

import psycopg
import pytest
from api_client import client_for, signed_in
from fastapi.testclient import TestClient
from tenants import Tenant, create_tenant

from tests.auth_server import AuthServer

VENDOR = {"name": "Lakeside Example Electric LLC", "contact_email": "ann@example.com"}


@pytest.fixture
def headers(auth: AuthServer, tenant: Tenant) -> dict[str, str]:
    return signed_in(auth, tenant.user_id)


@pytest.fixture
def theirs(admin: psycopg.Connection) -> Tenant:
    return create_tenant(admin, "Theirs")


def vendor_rows(admin: psycopg.Connection) -> list[tuple[object, ...]]:
    return admin.execute(
        "SELECT organization_id, id, name, contact_email FROM app.vendors ORDER BY id"
    ).fetchall()


def test_an_added_vendor_is_listed_by_name(
    client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    added = client.post("/vendors", json=VENDOR, headers=headers)

    assert added.status_code == 201
    listed = client.get("/vendors", headers=headers).json()["vendors"]
    assert [vendor["name"] for vendor in listed] == [
        "Lakeside Example Electric LLC",
        "Northwind Example Roofing LLC",
    ]
    assert listed[0] == added.json() | {"latest_check": None, "latest_result": None}
    assert listed[1]["latest_check"]["id"] == str(tenant.check_run_id)


def test_a_vendor_shows_its_checks_newest_first(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    [(newer_id,)] = admin.execute(
        """
        INSERT INTO app.check_runs
          (organization_id, certificate_id, requirement_set_id, as_of, status, failure_reason,
           created_at)
        VALUES (%s, %s, %s, '2027-02-01', 'failed', 'scanned', now() + interval '1 minute')
        RETURNING id
        """,
        [tenant.organization_id, tenant.certificate_id, tenant.requirement_set_id],
    ).fetchall()

    vendor = client.get(f"/vendors/{tenant.vendor_id}", headers=headers).json()

    assert vendor["contact_email"] == "office@example.com"
    assert [check["id"] for check in vendor["checks"]] == [str(newer_id), str(tenant.check_run_id)]
    newest = vendor["checks"][0]
    assert (newest["status"], newest["failure_reason"]) == ("failed", "scanned")
    assert newest["as_of"] == "2027-02-01"
    [listed] = client.get("/vendors", headers=headers).json()["vendors"]
    assert listed["latest_check"] == {
        name: value for name, value in newest.items() if name not in ("issues", "changes")
    }


def test_a_vendor_can_be_corrected(
    client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    path = f"/vendors/{tenant.vendor_id}"

    # Spaces around a value are never meant, and would only confuse a person comparing names.
    response = client.put(path, json=VENDOR | {"name": f" {VENDOR['name']} "}, headers=headers)

    assert response.status_code == 200
    assert response.json() == VENDOR | {"id": str(tenant.vendor_id)}
    assert client.get(path, headers=headers).json()["name"] == VENDOR["name"]


@pytest.mark.parametrize(
    "change",
    [
        {"name": ""},
        {"name": "   "},
        {"name": "a" * 201},
        {"name": "Two\nlines"},
        {"name": "Null\x00"},
        {"name": None},
        {"contact_email": ""},
        {"contact_email": "ann"},
        {"contact_email": "ann@example"},
        {"contact_email": "ann@example.com, bob@example.com"},
        {"contact_email": "ann@example.com\nBcc: bob@example.com"},
        {"contact_email": f"{'a' * 250}@example.com"},
    ],
)
def test_an_invalid_vendor_is_refused(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    change: dict[str, object],
) -> None:
    before = vendor_rows(admin)

    for response in (
        client.post("/vendors", json=VENDOR | change, headers=headers),
        client.put(f"/vendors/{tenant.vendor_id}", json=VENDOR | change, headers=headers),
    ):
        assert response.status_code == 422
        assert response.json() == {
            "code": "invalid_request",
            "message": "Some of the values are missing or not valid.",
        }
    assert vendor_rows(admin) == before


def test_another_organizations_vendors_do_not_exist(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], theirs: Tenant
) -> None:
    before = vendor_rows(admin)

    for vendor_id in (theirs.vendor_id, uuid4()):
        for response in (
            client.get(f"/vendors/{vendor_id}", headers=headers),
            client.put(f"/vendors/{vendor_id}", json=VENDOR, headers=headers),
        ):
            assert response.status_code == 404
            assert response.json()["code"] == "not_found"
    listed = client.get("/vendors", headers=headers).json()["vendors"]
    assert str(theirs.vendor_id) not in [vendor["id"] for vendor in listed]
    assert vendor_rows(admin) == before


def test_vendor_details_are_not_logged(
    api_url: str, auth: AuthServer, tenant: Tenant, capsys: pytest.CaptureFixture[str]
) -> None:
    headers = signed_in(auth, tenant.user_id)
    with client_for(api_url, auth.url) as client:
        client.post("/vendors", json=VENDOR, headers=headers)
        client.post("/vendors", json=VENDOR | {"contact_email": "ann@"}, headers=headers)

    output = capsys.readouterr()
    assert output.out.count("/vendors") == 2, "the test must see the logs"
    for text in (VENDOR["name"], "ann@"):
        assert text not in output.out + output.err
