import time

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from coverlane.api.app import build_app
from coverlane.settings import ApiSettings

# 192.0.2.0/24 is reserved for documentation, so connections to it hang or fail.
UNREACHABLE_DATABASE_URL = (
    "postgresql://user:hidden-password@192.0.2.1:5432/app?sslmode=verify-full"
)


def client_for(database_url: str) -> TestClient:
    settings = ApiSettings(
        api_database_url=SecretStr(database_url),
        supabase_url="http://127.0.0.1:9",
        supabase_secret_key=SecretStr("sb_secret_unused"),
    )
    return TestClient(build_app(settings))


def test_health_is_ok_when_the_database_answers(api_url: str) -> None:
    client = client_for(api_url)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_is_unavailable_when_the_database_is_unreachable(
    capsys: pytest.CaptureFixture[str],
) -> None:
    client = client_for(UNREACHABLE_DATABASE_URL)

    started = time.monotonic()
    response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
    assert time.monotonic() - started < 5
    logs = capsys.readouterr().out
    assert "database_unreachable" in logs
    assert "hidden-password" not in logs


def test_the_host_sees_a_running_api_even_without_a_database() -> None:
    client = client_for(UNREACHABLE_DATABASE_URL)

    response = client.get("/alive")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
