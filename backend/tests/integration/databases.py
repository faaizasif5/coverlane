"""Builds databases from the migrations, apart from the one that `pnpm dev` uses."""

import os
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from psycopg import sql

ADMIN_URL = os.environ.get(
    "TEST_ADMIN_DATABASE_URL", "postgresql://postgres:postgres@127.0.0.1:54322/postgres"
)
SUPABASE_FOLDER = Path(__file__).parents[3] / "supabase"
_SETUP_LOCK = 1


def create_database(name: str, *, samples: bool = False) -> str:
    """Create an empty database with every migration applied, and return its owner's URL.

    Replaces an earlier one with the same name.
    """
    files = [*sorted((SUPABASE_FOLDER / "migrations").glob("*.sql")), SUPABASE_FOLDER / "seed.sql"]
    if samples:
        files += [SUPABASE_FOLDER / "sample.sql", SUPABASE_FOLDER / "sample-requirements.sql"]
    url = url_of(name)
    with psycopg.connect(ADMIN_URL, autocommit=True) as server:
        # Migrations and the seed change roles, which every database on the server shares.
        server.execute("SELECT pg_advisory_lock(%s)", [_SETUP_LOCK])
        _drop(server, name)
        server.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        with psycopg.connect(url) as database:
            for file in files:
                database.execute(file.read_bytes())
    return url


def drop_database(name: str) -> None:
    with psycopg.connect(ADMIN_URL, autocommit=True) as server:
        _drop(server, name)


def url_of(name: str) -> str:
    return urlsplit(ADMIN_URL)._replace(path=name).geturl()


def log_in_as(url: str, credentials: str) -> str:
    parts = urlsplit(url)
    return parts._replace(netloc=f"{credentials}@{parts.hostname}:{parts.port}").geturl()


def _drop(server: psycopg.Connection, name: str) -> None:
    server.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
