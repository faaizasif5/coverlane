from pathlib import Path
from typing import Annotated, Literal

from pydantic import AfterValidator, Field, PostgresDsn, SecretStr, TypeAdapter
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]

_postgres_url = TypeAdapter(PostgresDsn)


def _require_postgres_url(value: SecretStr) -> SecretStr:
    _postgres_url.validate_python(value.get_secret_value())
    return value


PostgresUrl = Annotated[SecretStr, AfterValidator(_require_postgres_url)]


class _Settings(BaseSettings):
    # A rejected value could be a mistyped secret, so errors never echo it.
    model_config = SettingsConfigDict(frozen=True, hide_input_in_errors=True)

    log_level: LogLevel = "INFO"


class ApiSettings(_Settings):
    api_database_url: PostgresUrl


class LlmSettings(_Settings):
    groq_api_key: SecretStr = Field(min_length=1)
    groq_model: str = "openai/gpt-oss-120b"


class WorkerSettings(LlmSettings):
    worker_database_url: PostgresUrl
    # Relative to the folder the worker starts in.
    certificates_folder: Path = Path("certificates")


def load_api_settings() -> ApiSettings:
    """Read the API's settings from the environment, failing if any are missing or invalid."""
    return ApiSettings()  # pyright: ignore[reportCallIssue]


def load_worker_settings() -> WorkerSettings:
    """Read the worker's settings from the environment, failing if any are missing or invalid."""
    return WorkerSettings()  # pyright: ignore[reportCallIssue]


def load_llm_settings() -> LlmSettings:
    """Read the LLM's settings from the environment, failing if any are missing or invalid."""
    return LlmSettings()  # pyright: ignore[reportCallIssue]
