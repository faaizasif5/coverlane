"""Calls the API the way the web server does."""

from uuid import UUID

from fastapi.testclient import TestClient
from pydantic import SecretStr

from coverlane.api.app import build_app
from coverlane.settings import ApiSettings
from tests.auth_server import AuthServer


def client_for(database_url: str, auth_url: str) -> TestClient:
    """Tests that read the logs call this themselves, because pytest gives each fixture's setup
    another output than the test."""
    settings = ApiSettings(api_database_url=SecretStr(database_url), supabase_url=auth_url)
    return TestClient(build_app(settings))


def signed_in(auth: AuthServer, user_id: UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {auth.token(user_id)}"}
