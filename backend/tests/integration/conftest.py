import os
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
import pytest
from api_client import client_for
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg_pool import ConnectionPool
from tenants import Tenant, create_tenant

from coverlane.infrastructure.database import create_pool
from tests.auth_server import AuthServer, auth_server

# Runs with different names can go side by side.
TEST_DATABASE = os.environ.get("TEST_DATABASE", "coverlane_test")
_SETUP_LOCK = 1
SUPABASE_FOLDER = Path(__file__).parents[3] / "supabase"
ADMIN_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
)


def log_in_as(url: str, credentials: str) -> str:
    parts = urlsplit(url)
    return parts._replace(netloc=f"{credentials}@{parts.hostname}:{parts.port}").geturl()


@pytest.fixture(scope="session")
def admin_url() -> str:
    """Create an empty test database with every migration applied. Its owner bypasses RLS."""
    name = sql.Identifier(TEST_DATABASE)
    url = urlsplit(ADMIN_URL)._replace(path=TEST_DATABASE).geturl()
    with psycopg.connect(ADMIN_URL, autocommit=True) as server:
        # Migrations and the seed change roles, which every database on the server shares.
        server.execute("SELECT pg_advisory_lock(%s)", [_SETUP_LOCK])
        server.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(name))
        server.execute(sql.SQL("CREATE DATABASE {}").format(name))

        with psycopg.connect(url) as database:
            for file in sorted((SUPABASE_FOLDER / "migrations").glob("*.sql")):
                database.execute(file.read_bytes())
            database.execute((SUPABASE_FOLDER / "seed.sql").read_bytes())
    return url


@pytest.fixture
def admin(admin_url: str) -> Iterator[psycopg.Connection]:
    """A connection for arranging and inspecting data. Leaves every table empty."""
    with psycopg.connect(admin_url, autocommit=True) as connection:
        yield connection
        connection.execute("TRUNCATE app.organizations CASCADE")
        connection.execute(
            """
            TRUNCATE langgraph.checkpoints, langgraph.checkpoint_blobs, langgraph.checkpoint_writes
            """
        )


@pytest.fixture(scope="session")
def api_url(admin_url: str) -> str:
    return log_in_as(admin_url, "coverlane_api:local-api")


@pytest.fixture(scope="session")
def worker_url(admin_url: str) -> str:
    return log_in_as(admin_url, "coverlane_worker:local-worker")


@pytest.fixture
def worker_pool(worker_url: str) -> Iterator[ConnectionPool]:
    with create_pool(worker_url, max_size=5) as pool:
        yield pool


@pytest.fixture
def tenant(admin: psycopg.Connection) -> Tenant:
    return create_tenant(admin, "Sample General Contractors Inc.")


@pytest.fixture
def auth() -> Iterator[AuthServer]:
    with auth_server() as server:
        yield server


@pytest.fixture
def client(api_url: str, auth: AuthServer) -> Iterator[TestClient]:
    with client_for(api_url, auth.url) as client:
        yield client
