import os
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo

TEST_DATABASE = "coverlane_test"
SUPABASE_FOLDER = Path(__file__).parents[3] / "supabase"
ADMIN_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
)


@pytest.fixture(scope="session")
def admin_url() -> str:
    """Create an empty test database with every migration applied. Its owner bypasses RLS."""
    name = sql.Identifier(TEST_DATABASE)
    with psycopg.connect(ADMIN_URL, autocommit=True) as server:
        server.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(name))
        server.execute(sql.SQL("CREATE DATABASE {}").format(name))

    url = make_conninfo(ADMIN_URL, dbname=TEST_DATABASE)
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


@pytest.fixture(scope="session")
def api_url(admin_url: str) -> str:
    return make_conninfo(admin_url, user="coverlane_api", password="local-api")  # noqa: S106


@pytest.fixture(scope="session")
def worker_url(admin_url: str) -> str:
    return make_conninfo(admin_url, user="coverlane_worker", password="local-worker")  # noqa: S106
