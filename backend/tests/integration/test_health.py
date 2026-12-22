import os
import time

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from coverlane.api.app import build_app
from coverlane.settings import Settings

LOCAL_DATABASE_URL = "postgresql://postgres:postgres@127.0.0.1:54322/postgres"

# 192.0.2.0/24 is reserved for documentation, so connections to it hang or fail.
UNREACHABLE_DATABASE_URL = "postgresql://user:hidden-password@192.0.2.1:5432/app"


def client_for(database_url: str) -> TestClient:
    return TestClient(build_app(Settings(database_url=SecretStr(database_url))))


def test_health_is_ok_when_the_database_answers() -> None:
    client = client_for(os.environ.get("DATABASE_URL", LOCAL_DATABASE_URL))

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
