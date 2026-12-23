"""One organization can never read or write another's data, on any table a role can use."""

from collections.abc import Iterator

import psycopg
import pytest
from psycopg import errors, sql
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from tenants import Tenant, create_tenant
from test_schema import API, TABLE_GRANTS, UPDATABLE_COLUMNS, WORKER

from coverlane.infrastructure.database import create_pool, organization_transaction

# Memberships are read before the organization is known, so test_members.py covers them.
READABLE = sorted(
    (role, table)
    for role, table, action in TABLE_GRANTS
    if action == "SELECT" and table != "organization_members"
)
# The worker claims jobs before it knows the organization, so test_jobs.py covers that case.
HIDDEN_WITHOUT_ORGANIZATION = [item for item in READABLE if item != (WORKER, "jobs")]
INSERTABLE = sorted((role, table) for role, table, action in TABLE_GRANTS if action == "INSERT")


@pytest.fixture
def pools(api_url: str, worker_url: str) -> Iterator[dict[str, ConnectionPool]]:
    """One connection per role, so every transaction reuses the same one."""
    with create_pool(api_url, max_size=1) as api, create_pool(worker_url, max_size=1) as worker:
        yield {"coverlane_api": api, "coverlane_worker": worker}


@pytest.fixture
def ours(admin: psycopg.Connection) -> Tenant:
    return create_tenant(admin, "Ours")


@pytest.fixture
def theirs(admin: psycopg.Connection) -> Tenant:
    return create_tenant(admin, "Theirs")


def count_rows(connection: psycopg.Connection, table: str) -> int:
    row = connection.execute(
        sql.SQL("SELECT count(*) FROM {}").format(sql.Identifier("app", table))
    ).fetchone()
    assert row is not None
    return row[0]


def test_every_table_has_a_row_to_attack(
    admin: psycopg.Connection, ours: Tenant, theirs: Tenant
) -> None:
    tables = admin.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'app'").fetchall()

    assert {name: count_rows(admin, name) for (name,) in tables} == {name: 2 for (name,) in tables}


@pytest.mark.parametrize(("role", "table"), READABLE)
def test_only_the_current_organizations_rows_are_visible(
    pools: dict[str, ConnectionPool], ours: Tenant, theirs: Tenant, role: str, table: str
) -> None:
    owner = "id" if table == "organizations" else "organization_id"
    query = sql.SQL("SELECT {} FROM {}").format(sql.Identifier(owner), sql.Identifier("app", table))

    for tenant in (ours, theirs):
        with organization_transaction(pools[role], tenant.organization_id) as connection:
            assert connection.execute(query).fetchall() == [(tenant.organization_id,)]


@pytest.mark.parametrize(("role", "table"), HIDDEN_WITHOUT_ORGANIZATION)
@pytest.mark.usefixtures("theirs")
def test_a_reused_connection_without_an_organization_sees_nothing(
    pools: dict[str, ConnectionPool], ours: Tenant, role: str, table: str
) -> None:
    with pools[role].connection() as connection:
        assert count_rows(connection, table) == 0
    with organization_transaction(pools[role], ours.organization_id) as connection:
        assert count_rows(connection, table) == 1
    with pools[role].connection() as connection:
        assert count_rows(connection, table) == 0


@pytest.mark.parametrize(("role", "table"), INSERTABLE)
def test_rows_cannot_be_added_to_another_organization(
    admin: psycopg.Connection,
    pools: dict[str, ConnectionPool],
    ours: Tenant,
    theirs: Tenant,
    role: str,
    table: str,
) -> None:
    # Copy their own valid row, so only the policy can reject it.
    cursor = admin.execute(
        sql.SQL("SELECT * FROM {} WHERE organization_id = %s").format(sql.Identifier("app", table)),
        [theirs.organization_id],
    )
    assert cursor.description is not None
    columns = [column.name for column in cursor.description if column.name != "id"]
    row: dict[str, object] = dict(
        zip([column.name for column in cursor.description], cursor.fetchone() or (), strict=True)
    )
    insert = sql.SQL("INSERT INTO {} ({}) VALUES ({})").format(
        sql.Identifier("app", table),
        sql.SQL(", ").join(map(sql.Identifier, columns)),
        sql.SQL(", ").join(sql.Placeholder() * len(columns)),
    )

    with (
        pytest.raises(errors.InsufficientPrivilege, match="row-level security"),
        organization_transaction(pools[role], ours.organization_id) as connection,
    ):
        connection.execute(
            insert,
            [Jsonb(value) if isinstance(value := row[name], dict) else value for name in columns],
        )


@pytest.mark.parametrize(("role", "table", "column"), sorted(UPDATABLE_COLUMNS))
def test_another_organizations_rows_cannot_be_changed(
    pools: dict[str, ConnectionPool],
    ours: Tenant,
    theirs: Tenant,
    role: str,
    table: str,
    column: str,
) -> None:
    owner = "id" if table == "organizations" else "organization_id"
    update = sql.SQL("UPDATE {0} SET {1} = {1} WHERE {2} = %s").format(
        sql.Identifier("app", table), sql.Identifier(column), sql.Identifier(owner)
    )

    with organization_transaction(pools[role], ours.organization_id) as connection:
        assert connection.execute(update, [theirs.organization_id]).rowcount == 0
        assert connection.execute(update, [ours.organization_id]).rowcount == 1


@pytest.mark.parametrize("theirs_is", ["certificate", "requirements"])
def test_a_run_cannot_reference_another_organizations_rows(
    pools: dict[str, ConnectionPool], ours: Tenant, theirs: Tenant, theirs_is: str
) -> None:
    certificate_id = (theirs if theirs_is == "certificate" else ours).certificate_id
    requirement_set_id = (theirs if theirs_is == "requirements" else ours).requirement_set_id
    with (
        pytest.raises(errors.ForeignKeyViolation),
        organization_transaction(pools[API], ours.organization_id) as connection,
    ):
        connection.execute(
            """
            INSERT INTO app.check_runs
              (organization_id, certificate_id, requirement_set_id, as_of)
            VALUES (%s, %s, %s, '2027-01-15')
            """,
            [ours.organization_id, certificate_id, requirement_set_id],
        )


def test_a_failed_transaction_saves_nothing_and_clears_the_organization(
    admin: psycopg.Connection, pools: dict[str, ConnectionPool], ours: Tenant
) -> None:
    def save_a_run_then_fail() -> None:
        with organization_transaction(pools[API], ours.organization_id) as connection:
            connection.execute(
                """
                INSERT INTO app.check_runs
                  (organization_id, certificate_id, requirement_set_id, as_of)
                VALUES (%s, %s, %s, '2027-01-15')
                """,
                [ours.organization_id, ours.certificate_id, ours.requirement_set_id],
            )
            raise RuntimeError

    with pytest.raises(RuntimeError):
        save_a_run_then_fail()

    assert count_rows(admin, "check_runs") == 1
    with pools[API].connection() as connection:
        assert count_rows(connection, "check_runs") == 0
