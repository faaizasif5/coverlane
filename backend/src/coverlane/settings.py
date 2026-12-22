from typing import Annotated, Literal

from pydantic import AfterValidator, PostgresDsn, SecretStr, TypeAdapter
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]

_postgres_url = TypeAdapter(PostgresDsn)


def _require_postgres_url(value: SecretStr) -> SecretStr:
    _postgres_url.validate_python(value.get_secret_value())
    return value


class Settings(BaseSettings):
    # A rejected value could be a mistyped secret, so errors never echo it.
    model_config = SettingsConfigDict(frozen=True, hide_input_in_errors=True)

    database_url: Annotated[SecretStr, AfterValidator(_require_postgres_url)]
    log_level: LogLevel = "INFO"


def load_settings() -> Settings:
    """Read settings from the environment, failing if any are missing or invalid."""
    return Settings()  # pyright: ignore[reportCallIssue]
