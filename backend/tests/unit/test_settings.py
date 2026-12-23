from collections.abc import Callable

import pytest
from pydantic import ValidationError

from coverlane.settings import load_api_settings, load_llm_settings, load_worker_settings


@pytest.fixture(autouse=True)
def other_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "unused")
    monkeypatch.setenv("SUPABASE_URL", "http://127.0.0.1:54321")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_secret_unused")


both_processes = pytest.mark.parametrize(
    ("load", "variable"),
    [(load_api_settings, "API_DATABASE_URL"), (load_worker_settings, "WORKER_DATABASE_URL")],
    ids=["api", "worker"],
)


@both_processes
def test_reads_the_database_url_for_that_process(
    monkeypatch: pytest.MonkeyPatch, load: Callable[[], object], variable: str
) -> None:
    monkeypatch.setenv(variable, "postgresql://user:secret@db.example:5432/app")

    settings = load()

    url = getattr(settings, variable.lower())
    assert url.get_secret_value() == "postgresql://user:secret@db.example:5432/app"


@both_processes
def test_a_missing_database_url_is_reported_by_name(
    monkeypatch: pytest.MonkeyPatch, load: Callable[[], object], variable: str
) -> None:
    monkeypatch.delenv(variable, raising=False)

    with pytest.raises(ValidationError, match=variable.lower()):
        load()


@both_processes
def test_an_invalid_database_url_is_rejected_without_revealing_it(
    monkeypatch: pytest.MonkeyPatch, load: Callable[[], object], variable: str
) -> None:
    monkeypatch.setenv(variable, "mysql://user:secret@db.example/app")

    with pytest.raises(ValidationError, match=variable.lower()) as error:
        load()

    assert "secret" not in str(error.value)


@pytest.mark.parametrize("load", [load_llm_settings, load_worker_settings])
@pytest.mark.parametrize("key", [None, ""])
def test_a_missing_groq_key_is_reported_by_name(
    monkeypatch: pytest.MonkeyPatch, load: Callable[[], object], key: str | None
) -> None:
    monkeypatch.setenv("WORKER_DATABASE_URL", "postgresql://user:secret@db.example:5432/app")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    if key is not None:
        monkeypatch.setenv("GROQ_API_KEY", key)

    with pytest.raises(ValidationError, match="groq_api_key"):
        load()


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://project.supabase.co/", "https://project.supabase.co"),
        ("http://127.0.0.1:54321", "http://127.0.0.1:54321"),
        ("http://localhost:54321", "http://localhost:54321"),
    ],
)
def test_reads_the_supabase_url(monkeypatch: pytest.MonkeyPatch, url: str, expected: str) -> None:
    monkeypatch.setenv("API_DATABASE_URL", "postgresql://user:secret@db.example:5432/app")
    monkeypatch.setenv("SUPABASE_URL", url)

    assert load_api_settings().supabase_url == expected


@pytest.mark.parametrize(
    "url",
    ["", "project.supabase.co", "http://project.supabase.co", "http://127.0.0.1.evil.example"],
)
def test_token_keys_never_come_over_an_unprotected_connection(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    monkeypatch.setenv("API_DATABASE_URL", "postgresql://user:secret@db.example:5432/app")
    monkeypatch.setenv("SUPABASE_URL", url)

    with pytest.raises(ValidationError, match="supabase_url"):
        load_api_settings()


@both_processes
def test_the_publishable_key_is_refused_without_revealing_it(
    monkeypatch: pytest.MonkeyPatch, load: Callable[[], object], variable: str
) -> None:
    monkeypatch.setenv(variable, "postgresql://user:secret@db.example:5432/app")
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "sb_publishable_example")

    with pytest.raises(ValidationError, match="supabase_secret_key") as error:
        load()

    assert "sb_publishable_example" not in str(error.value)
