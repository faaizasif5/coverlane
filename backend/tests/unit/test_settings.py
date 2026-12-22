import pytest
from pydantic import ValidationError

from coverlane.settings import load_settings


def test_reads_values_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:secret@db.example:5432/app")

    settings = load_settings()

    assert settings.database_url.get_secret_value() == (
        "postgresql://user:secret@db.example:5432/app"
    )


def test_a_missing_database_url_is_reported_by_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError, match="database_url"):
        load_settings()


def test_an_invalid_database_url_is_rejected_without_revealing_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DATABASE_URL", "mysql://user:secret@db.example/app")

    with pytest.raises(ValidationError, match="database_url") as error:
        load_settings()

    assert "secret" not in str(error.value)
