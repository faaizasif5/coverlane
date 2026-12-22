"""LangGraph's tables match its installed version, and only the worker can use them."""

import psycopg
import pytest
from langgraph.checkpoint.postgres import PostgresSaver
from psycopg import sql

TABLES = ["checkpoint_blobs", "checkpoint_writes", "checkpoints"]


def describe(admin: psycopg.Connection, schema: str) -> tuple[list[object], list[object]]:
    """Return the schema's columns and indexes, except LangGraph's own migration history."""
    columns = admin.execute(
        """
        SELECT table_name, column_name, data_type, is_nullable, column_default
        FROM information_schema.columns
        WHERE table_schema = %s AND table_name <> 'checkpoint_migrations'
        ORDER BY table_name, column_name
        """,
        [schema],
    ).fetchall()
    indexes = admin.execute(
        """
        SELECT tablename, replace(indexdef, schemaname || '.', '') FROM pg_indexes
        WHERE schemaname = %s AND tablename <> 'checkpoint_migrations'
        ORDER BY tablename, indexname
        """,
        [schema],
    ).fetchall()
    return [*columns], [*indexes]


def test_the_tables_match_the_installed_langgraph(
    admin: psycopg.Connection, admin_url: str
) -> None:
    schema = "langgraph_reference"
    admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    try:
        with PostgresSaver.from_conn_string(f"{admin_url}?options=-csearch_path%3D{schema}") as own:
            own.setup()

        assert describe(admin, "langgraph") == describe(admin, schema)
    finally:
        admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


def test_only_the_worker_has_grants(admin: psycopg.Connection) -> None:
    grants = admin.execute(
        """
        SELECT grantee, table_name, privilege_type FROM information_schema.role_table_grants
        WHERE table_schema = 'langgraph' AND grantee <> 'postgres'
        """
    ).fetchall()

    assert set(grants) == {
        ("coverlane_worker", table, action)
        for table in TABLES
        for action in ("SELECT", "INSERT", "UPDATE")
    }


@pytest.mark.parametrize("role", ["coverlane_api", "anon", "authenticated", "service_role"])
def test_other_roles_cannot_reach_the_schema(admin: psycopg.Connection, role: str) -> None:
    allowed = admin.execute(
        "SELECT has_schema_privilege(%s, 'langgraph', 'USAGE')", [role]
    ).fetchone()

    assert allowed == (False,)
