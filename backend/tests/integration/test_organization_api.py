"""The API answers only for the organization of the user that the token names."""

from uuid import uuid4

import psycopg
import pytest
from api_client import client_for, signed_in
from fastapi.testclient import TestClient
from tenants import Tenant, create_tenant

from tests.auth_server import AuthServer


def test_each_user_sees_their_own_organization(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer
) -> None:
    tenants = {name: create_tenant(admin, name) for name in ("Ours", "Theirs")}

    for name, tenant in tenants.items():
        response = client.get("/organization", headers=signed_in(auth, tenant.user_id))

        assert response.status_code == 200
        assert response.json() == {"name": name, "demo_ends_at": None}


def test_the_caller_cannot_choose_an_organization(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer
) -> None:
    ours, theirs = create_tenant(admin, "Ours"), create_tenant(admin, "Theirs")
    other = str(theirs.organization_id)

    response = client.get(
        "/organization",
        params={"organization_id": other},
        headers=signed_in(auth, ours.user_id) | {"X-Organization-Id": other},
    )

    assert response.json() == {"name": "Ours", "demo_ends_at": None}


@pytest.mark.parametrize("header", [None, "", "Bearer", "Bearer abc", "Basic abc"])
def test_without_a_valid_token_the_answer_is_401(client: TestClient, header: str | None) -> None:
    response = client.get("/organization", headers={"Authorization": header} if header else {})

    assert response.status_code == 401
    assert response.json()["code"] == "not_signed_in"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_a_user_without_an_organization_gets_403(client: TestClient, auth: AuthServer) -> None:
    response = client.get("/organization", headers=signed_in(auth, uuid4()))

    assert response.status_code == 403
    assert response.json()["code"] == "no_organization"


def test_without_the_public_keys_the_answer_is_503(
    api_url: str, auth: AuthServer, tenant: Tenant, capsys: pytest.CaptureFixture[str]
) -> None:
    auth.status = 500

    with client_for(api_url, auth.url) as client:
        response = client.get("/organization", headers=signed_in(auth, tenant.user_id))

    assert response.status_code == 503
    assert response.json()["code"] == "unavailable"
    assert "signing_keys_unavailable" in capsys.readouterr().out


def test_without_the_database_the_answer_is_503_and_nothing_leaks(
    auth: AuthServer, capsys: pytest.CaptureFixture[str]
) -> None:
    url = "postgresql://user:hidden-password@127.0.0.1:9/app"
    with client_for(url, auth.url) as client:
        response = client.get("/organization", headers=signed_in(auth, uuid4()))

    assert response.status_code == 503
    assert response.json()["code"] == "unavailable"
    logs = capsys.readouterr().out
    assert "database_error" in logs
    assert "hidden-password" not in logs + response.text


def test_neither_tokens_nor_emails_are_logged(
    api_url: str, auth: AuthServer, tenant: Tenant, capsys: pytest.CaptureFixture[str]
) -> None:
    valid, refused = auth.token(tenant.user_id), auth.token(tenant.user_id, aud="anon")

    with client_for(api_url, auth.url) as client:
        for token in (valid, refused):
            client.get("/organization", headers={"Authorization": f"Bearer {token}"})

    output = capsys.readouterr()
    assert output.out.count("/organization") == 2, "the test must see the logs"
    for text in (valid, refused, "sam@example.com"):
        assert text not in output.out + output.err


def test_only_the_health_check_works_without_signing_in(client: TestClient) -> None:
    paths = client.get("/openapi.json").json()["paths"]

    unprotected = {
        path
        for path, methods in paths.items()
        for operation in methods.values()
        if not operation.get("security")
    }
    assert unprotected == {"/health"}
