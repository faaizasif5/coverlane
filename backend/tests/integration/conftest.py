import os
from collections.abc import Iterator

import psycopg
import pytest
from api_client import client_for
from databases import create_database, log_in_as
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool
from tenants import Tenant, create_tenant

from coverlane.infrastructure.database import create_pool
from tests.auth_server import AuthServer, auth_server

# Runs with different names can go side by side.
TEST_DATABASE = os.environ.get("TEST_DATABASE", "coverlane_test")


@pytest.fixture(scope="session")
def admin_url() -> str:
    """Create an empty test database with every migration applied. Its owner bypasses RLS."""
    return create_database(TEST_DATABASE)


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
def guest_accounts(admin: psycopg.Connection) -> Iterator[None]:
    """The part of Supabase Auth's table that deletion uses. Test databases have none."""
    admin.execute("CREATE SCHEMA auth")
    admin.execute(
        """
        CREATE TABLE auth.users (id uuid PRIMARY KEY, is_anonymous boolean, created_at timestamptz)
        """
    )
    yield
    admin.execute("DROP SCHEMA auth CASCADE")


@pytest.fixture
def auth() -> Iterator[AuthServer]:
    with auth_server() as server:
        yield server


@pytest.fixture
def client(api_url: str, auth: AuthServer) -> Iterator[TestClient]:
    with client_for(api_url, auth.url) as client:
        yield client
