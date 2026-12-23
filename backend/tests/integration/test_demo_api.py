"""Guests open a demo, and can do nothing with it once it has ended."""

from collections.abc import Iterator
from uuid import UUID, uuid4

import psycopg
import pytest
from api_client import client_for, signed_in
from fastapi.testclient import TestClient
from tenants import Tenant, create_tenant

from tests.auth_server import AuthServer

# So that every table is emptied after each test.
pytestmark = pytest.mark.usefixtures("admin")


@pytest.fixture
def client(api_url: str, auth: AuthServer) -> Iterator[TestClient]:
    with client_for(api_url, auth.url, demo_enabled=True) as client:
        yield client


def as_guest(auth: AuthServer, user_id: UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {auth.token(user_id, is_anonymous=True)}"}


@pytest.fixture
def guest(auth: AuthServer) -> dict[str, str]:
    return as_guest(auth, uuid4())


def test_a_guest_opens_a_demo_once(client: TestClient, guest: dict[str, str]) -> None:
    opened = client.post("/demo", headers=guest)
    again = client.post("/demo", headers=guest)

    assert opened.status_code == 201
    vendor_id = opened.json()["vendor_id"]
    [vendor] = client.get("/vendors", headers=guest).json()["vendors"]
    assert vendor["id"] == vendor_id
    assert (again.status_code, again.json()["code"]) == (409, "already_has_organization")


def test_only_a_demo_says_when_it_ends(
    client: TestClient, auth: AuthServer, guest: dict[str, str], tenant: Tenant
) -> None:
    client.post("/demo", headers=guest)

    demo = client.get("/organization", headers=guest).json()
    normal = client.get("/organization", headers=signed_in(auth, tenant.user_id)).json()

    assert demo["demo_ends_at"] is not None
    assert normal["demo_ends_at"] is None


def test_a_signed_in_user_cannot_open_a_demo(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer
) -> None:
    response = client.post("/demo", headers=signed_in(auth, uuid4()))

    assert (response.status_code, response.json()["code"]) == (403, "guests_only")
    assert admin.execute("SELECT count(*) FROM app.organizations").fetchone() == (0,)


def test_the_demo_is_off_by_default(
    admin: psycopg.Connection, api_url: str, auth: AuthServer, guest: dict[str, str]
) -> None:
    with client_for(api_url, auth.url) as client:
        response = client.post("/demo", headers=guest)

    assert (response.status_code, response.json()["code"]) == (403, "demo_off")
    assert admin.execute("SELECT count(*) FROM app.organizations").fetchone() == (0,)


def test_a_full_demo_says_so(
    admin: psycopg.Connection, client: TestClient, guest: dict[str, str]
) -> None:
    admin.execute(
        """
        INSERT INTO app.organizations (name, ends_at)
        SELECT 'Demo', now() + interval '1 hour' FROM generate_series(1, 200)
        """
    )

    response = client.post("/demo", headers=guest)

    assert (response.status_code, response.json()["code"]) == (409, "demo_full")


def test_a_guest_can_neither_upload_nor_create_an_organization(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer, guest: dict[str, str]
) -> None:
    vendor_id = client.post("/demo", headers=guest).json()["vendor_id"]

    upload = client.post(
        f"/vendors/{vendor_id}/certificates?as_of=2027-03-01", content=b"%PDF-1.7", headers=guest
    )
    create = client.post("/organization", json={"name": "Mine"}, headers=as_guest(auth, uuid4()))

    for response in (upload, create):
        assert (response.status_code, response.json()["code"]) == (403, "not_for_guests")
    assert admin.execute("SELECT count(*) FROM app.certificates").fetchone() == (0,)
    assert admin.execute("SELECT count(*) FROM app.organizations").fetchone() == (1,)


def test_a_guest_cannot_see_another_demo(
    client: TestClient, auth: AuthServer, guest: dict[str, str]
) -> None:
    theirs = client.post("/demo", headers=as_guest(auth, uuid4())).json()["vendor_id"]
    client.post("/demo", headers=guest)

    response = client.get(f"/vendors/{theirs}", headers=guest)

    assert (response.status_code, response.json()["code"]) == (404, "not_found")


def test_every_endpoint_refuses_a_demo_that_has_ended(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer
) -> None:
    demo = create_tenant(admin, "Demo")
    headers = as_guest(auth, demo.user_id)
    paths = client.get("/openapi.json").json()["paths"]
    endpoints = [
        (method.upper(), path.format(vendor_id=demo.vendor_id, check_id=demo.check_run_id))
        for path, methods in paths.items()
        for method in methods
        if path not in ("/health", "/demo")
    ]
    assert len(endpoints) > 10
    admin.execute(
        "UPDATE app.organizations SET ends_at = now() - interval '1 second' WHERE id = %s",
        [demo.organization_id],
    )

    for method, path in endpoints:
        if (method, path) == ("POST", "/organization"):
            continue
        response = client.request(method, path, headers=headers)
        # Uploading is refused for every guest.
        assert (response.status_code, response.json()["code"]) in (
            (403, "demo_ended"),
            (403, "not_for_guests"),
        ), (method, path)


def test_a_guest_whose_demo_was_deleted_is_told_the_same(
    client: TestClient, guest: dict[str, str]
) -> None:
    response = client.get("/vendors", headers=guest)

    assert (response.status_code, response.json()["code"]) == (403, "demo_ended")
