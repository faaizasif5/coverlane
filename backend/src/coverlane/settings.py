from typing import Annotated, Literal
from urllib.parse import urlsplit

from psycopg import ProgrammingError
from psycopg.conninfo import conninfo_to_dict
from pydantic import AfterValidator, Field, PostgresDsn, SecretStr, TypeAdapter
from pydantic_settings import BaseSettings, SettingsConfigDict

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]

_LOCAL_HOSTS = {"127.0.0.1", "localhost"}

_postgres_url = TypeAdapter(PostgresDsn)


def _require_postgres_url(value: SecretStr) -> SecretStr:
    """Refuse a database elsewhere if anyone on the way could read or replace the data."""
    url = value.get_secret_value()
    _postgres_url.validate_python(url)
    try:
        # As the driver reads it, because options after the "?" can replace the host.
        options = conninfo_to_dict(url)
    except ProgrammingError:
        # The driver's message could contain the password.
        raise ValueError("must be a valid Postgres address") from None
    addresses = [options.get("host", ""), options.get("hostaddr", "127.0.0.1")]
    hosts = {host for each in addresses for host in str(each).split(",")}
    if not hosts <= _LOCAL_HOSTS and options.get("sslmode") != "verify-full":
        raise ValueError("must end with ?sslmode=verify-full, or be a database on this computer")
    return value


def _require_safe_url(value: str) -> str:
    """Refuse http, because anyone on the way could then replace the keys that check tokens."""
    url = urlsplit(value)
    is_local = url.hostname in _LOCAL_HOSTS
    if not url.hostname or not (url.scheme == "https" or (url.scheme == "http" and is_local)):
        raise ValueError("must start with https://, or be a local http:// address")
    return value.rstrip("/")


def _require_secret_key(value: SecretStr) -> SecretStr:
    """Refuse the publishable key, with which every file looks missing."""
    if not value.get_secret_value().startswith("sb_secret_"):
        raise ValueError("must be a secret key, which starts with sb_secret_")
    return value


SafeUrl = Annotated[str, AfterValidator(_require_safe_url)]
PostgresUrl = Annotated[SecretStr, AfterValidator(_require_postgres_url)]
SupabaseSecretKey = Annotated[SecretStr, AfterValidator(_require_secret_key)]


class _Settings(BaseSettings):
    # A rejected value could be a mistyped secret, so errors never echo it.
    model_config = SettingsConfigDict(frozen=True, hide_input_in_errors=True)

    log_level: LogLevel = "INFO"


class StorageSettings(_Settings):
    supabase_url: SafeUrl
    supabase_secret_key: SupabaseSecretKey


class ApiSettings(StorageSettings):
    api_database_url: PostgresUrl
    demo_enabled: bool = False
    break_it_enabled: bool = False
    # For each user (ADR 19). Everyone shares one free LLM quota.
    uploads_per_day: int = Field(default=10, ge=1)


class LlmSettings(_Settings):
    groq_api_key: SecretStr = Field(min_length=1)
    groq_model: str = "openai/gpt-oss-120b"
    # Reads scans from their picture (ADR 27). Off if empty.
    groq_vision_model: str = ""


class WorkerSettings(LlmSettings, StorageSettings):
    worker_database_url: PostgresUrl


def load_api_settings() -> ApiSettings:
    """Read the API's settings from the environment, failing if any are missing or invalid."""
    return ApiSettings()  # pyright: ignore[reportCallIssue]


def load_worker_settings() -> WorkerSettings:
    """Read the worker's settings from the environment, failing if any are missing or invalid."""
    return WorkerSettings()  # pyright: ignore[reportCallIssue]


def load_llm_settings() -> LlmSettings:
    """Read the LLM's settings from the environment, failing if any are missing or invalid."""
    return LlmSettings()  # pyright: ignore[reportCallIssue]
