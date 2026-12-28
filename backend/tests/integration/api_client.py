"""Calls the API the way the web server does."""

from datetime import date
from uuid import UUID

from fastapi.testclient import TestClient
from pydantic import SecretStr

from coverlane.api.app import build_app
from coverlane.api.caller import current_date
from coverlane.application.storage import FileError, FileProblem, Storage
from coverlane.settings import ApiSettings
from tests.auth_server import AuthServer
from tests.storage_server import SECRET_KEY


def client_for(
    database_url: str,
    auth_url: str,
    storage: Storage | None = None,
    *,
    today: date | None = None,
    demo_enabled: bool = False,
    break_it_enabled: bool = False,
    uploads_per_day: int = 5,
) -> TestClient:
    """Tests that read the logs call this themselves, because pytest gives each fixture's setup
    another output than the test."""
    settings = ApiSettings(
        api_database_url=SecretStr(database_url),
        supabase_url=auth_url,
        supabase_secret_key=SecretStr(SECRET_KEY),
        demo_enabled=demo_enabled,
        break_it_enabled=break_it_enabled,
        uploads_per_day=uploads_per_day,
    )
    app = build_app(settings)
    if storage:
        app.state.storage = storage
    if today:
        app.dependency_overrides[current_date] = lambda: today
    return TestClient(app)


def signed_in(auth: AuthServer, user_id: UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {auth.token(user_id)}"}


class MemoryStorage:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}
        self.broken: set[str] = set()

    def save(self, path: str, data: bytes) -> None:
        self._fail_if_broken("save")
        self.files[path] = data

    def read(self, path: str) -> bytes:
        return self.files[path]

    def delete(self, path: str) -> None:
        self._fail_if_broken("delete")
        self.files.pop(path, None)

    def _fail_if_broken(self, operation: str) -> None:
        if operation in self.broken:
            raise FileError(FileProblem.UNAVAILABLE)
