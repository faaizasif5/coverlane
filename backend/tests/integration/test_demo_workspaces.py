"""Demo workspaces: what a guest gets, and that only ended ones are ever deleted."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID, uuid4

import psycopg
import pytest
from processes import wait_until
from psycopg import errors, sql
from psycopg_pool import ConnectionPool
from runs import IN_FORCE, add_job, add_run
from tenants import Tenant, create_tenant

from coverlane.application.jobs import claim_job
from coverlane.infrastructure.database import create_pool, user_transaction

CREATE = "SELECT app.create_demo_workspace()"
DELETE = "SELECT app.delete_ended_demos()"


@pytest.fixture
def api_pool(api_url: str) -> Iterator[ConnectionPool]:
    with create_pool(api_url, max_size=2) as pool:
        yield pool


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


def end(admin: psycopg.Connection, organization_id: UUID, ago: str) -> None:
    """Turn an organization into a demo that ended this long ago."""
    admin.execute(
        "UPDATE app.organizations SET ends_at = now() - %s::interval WHERE id = %s",
        [ago, organization_id],
    )


def tables(admin: psycopg.Connection) -> list[tuple[str, str]]:
    """Return every table with an organization, and the column that holds it."""
    rows = admin.execute("SELECT tablename FROM pg_tables WHERE schemaname = 'app'").fetchall()
    return [(name, "id" if name == "organizations" else "organization_id") for (name,) in rows]


def tables_with_rows_of(admin: psycopg.Connection, organization_id: UUID) -> set[str]:
    return {
        name
        for name, column in tables(admin)
        if admin.execute(
            sql.SQL("SELECT FROM {} WHERE {} = %s LIMIT 1").format(
                sql.Identifier("app", name), sql.Identifier(column)
            ),
            [organization_id],
        ).rowcount
    }


def add_checkpoint(admin: psycopg.Connection, run_id: UUID) -> None:
    thread = str(run_id)
    admin.execute(
        """
        INSERT INTO langgraph.checkpoints (thread_id, checkpoint_id, checkpoint)
        VALUES (%s, '1', '{}')
        """,
        [thread],
    )
    admin.execute(
        """
        INSERT INTO langgraph.checkpoint_blobs (thread_id, channel, version, type)
        VALUES (%s, 'c', '1', 'empty')
        """,
        [thread],
    )
    admin.execute(
        """
        INSERT INTO langgraph.checkpoint_writes
          (thread_id, checkpoint_id, task_id, idx, channel, blob)
        VALUES (%s, '1', 't', 0, 'c', '')
        """,
        [thread],
    )


def threads(admin: psycopg.Connection) -> set[str]:
    return {
        thread
        for (thread,) in admin.execute(
            """
            SELECT thread_id FROM langgraph.checkpoints
            UNION SELECT thread_id FROM langgraph.checkpoint_blobs
            UNION SELECT thread_id FROM langgraph.checkpoint_writes
            """
        ).fetchall()
    }


def delete_ended(pool: ConnectionPool) -> int:
    with pool.connection() as connection:
        [(deleted,)] = connection.execute(DELETE).fetchall()
    return deleted


def test_a_demo_starts_with_a_vendor_and_requirements_and_lasts_a_day(
    admin: psycopg.Connection, api_pool: ConnectionPool
) -> None:
    user_id = uuid4()

    with user_transaction(api_pool, user_id) as connection:
        [(vendor_id,)] = connection.execute(CREATE).fetchall()

    assert admin.execute(
        """
        SELECT organization.name, organization.ends_at - organization.created_at = '24 hours',
               vendor.id, vendor.name, requirements.version, member.user_id
        FROM app.organizations AS organization
        JOIN app.vendors AS vendor ON vendor.organization_id = organization.id
        JOIN app.requirement_sets AS requirements ON requirements.organization_id = organization.id
        JOIN app.organization_members AS member ON member.organization_id = organization.id
        """
    ).fetchall() == [
        (
            "Sample General Contractors Inc.",
            True,
            vendor_id,
            "Northwind Example Roofing LLC",
            1,
            user_id,
        )
    ]


def test_a_guest_has_one_demo(admin: psycopg.Connection, api_pool: ConnectionPool) -> None:
    user_id = uuid4()
    with user_transaction(api_pool, user_id) as connection:
        connection.execute(CREATE)

    with pytest.raises(errors.UniqueViolation), user_transaction(api_pool, user_id) as connection:
        connection.execute(CREATE)

    assert admin.execute("SELECT count(*) FROM app.organizations").fetchone() == (1,)


def test_without_a_user_there_is_no_demo(api_pool: ConnectionPool) -> None:
    with pytest.raises(errors.InsufficientPrivilege), api_pool.connection() as connection:
        connection.execute(CREATE)


def test_only_200_demos_can_exist_at_once(
    admin: psycopg.Connection, api_pool: ConnectionPool, tenant: Tenant
) -> None:
    admin.execute(
        """
        INSERT INTO app.organizations (name, ends_at)
        SELECT 'Demo', now() + interval '1 hour' FROM generate_series(1, 199)
        """
    )
    with user_transaction(api_pool, uuid4()) as connection:
        connection.execute(CREATE)

    with (
        pytest.raises(errors.ConfigurationLimitExceeded),
        user_transaction(api_pool, uuid4()) as connection,
    ):
        connection.execute(CREATE)


@pytest.mark.usefixtures("guest_accounts")
def test_only_demos_that_ended_over_an_hour_ago_are_deleted(
    admin: psycopg.Connection, worker_pool: ConnectionPool
) -> None:
    normal, running, just_ended, ended = (
        create_tenant(admin, name) for name in ("Normal", "Running", "Just ended", "Ended")
    )
    end(admin, running.organization_id, "-1 hour")
    end(admin, just_ended.organization_id, "59 minutes")
    end(admin, ended.organization_id, "61 minutes")
    for tenant in (normal, running, just_ended, ended):
        add_checkpoint(admin, tenant.check_run_id)
    every_table = {name for name, _ in tables(admin)}
    assert tables_with_rows_of(admin, ended.organization_id) == every_table

    assert delete_ended(worker_pool) == 1

    assert tables_with_rows_of(admin, ended.organization_id) == set()
    kept = (normal, running, just_ended)
    for tenant in kept:
        assert tables_with_rows_of(admin, tenant.organization_id) == every_table
    assert threads(admin) == {str(tenant.check_run_id) for tenant in kept}
    assert delete_ended(worker_pool) == 0


def test_a_demo_with_a_corrected_certificate_is_deleted(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    """Its rows point at each other."""
    admin.execute(
        """
        WITH certificate AS (
          INSERT INTO app.certificates
            (organization_id, vendor_id, sample, sha256, supersedes_id)
          VALUES (%(organization)s, %(vendor)s, 'corrected', repeat('a', 64), %(certificate)s)
          RETURNING id
        )
        INSERT INTO app.check_runs
          (organization_id, certificate_id, requirement_set_id, as_of, previous_run_id)
        SELECT %(organization)s, id, %(requirements)s, '2026-12-01', %(run)s FROM certificate
        """,
        {
            "organization": tenant.organization_id,
            "vendor": tenant.vendor_id,
            "certificate": tenant.certificate_id,
            "requirements": tenant.requirement_set_id,
            "run": tenant.check_run_id,
        },
    )
    end(admin, tenant.organization_id, "2 hours")

    assert delete_ended(worker_pool) == 1
    assert tables_with_rows_of(admin, tenant.organization_id) == set()


@pytest.mark.parametrize(("lease_ends_in", "deleted"), [("1 minute", 0), ("-1 minute", 1)])
def test_a_demo_whose_check_is_running_waits(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    tenant: Tenant,
    lease_ends_in: str,
    deleted: int,
) -> None:
    end(admin, tenant.organization_id, "2 hours")
    run_id = add_run(admin, tenant, as_of=IN_FORCE)
    add_job(admin, tenant, run_id)
    admin.execute(
        """
        UPDATE app.jobs SET status = 'running', lease_owner = 'worker',
               lease_token = gen_random_uuid(), lease_expires_at = now() + %s::interval
        WHERE check_run_id = %s
        """,
        [lease_ends_in, run_id],
    )

    assert delete_ended(worker_pool) == deleted


def test_a_check_that_starts_during_the_deletion_keeps_its_demo(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    """Otherwise its worker would save progress for a check that no longer exists."""
    end(admin, tenant.organization_id, "2 hours")
    add_job(admin, tenant, add_run(admin, tenant, as_of=IN_FORCE))

    with ThreadPoolExecutor(1) as thread:
        with worker_pool.connection() as connection:
            assert claim_job(connection, "another worker", timedelta(minutes=1))
            deletion = thread.submit(delete_ended, worker_pool)
            wait_until(lambda: is_waiting_for_a_lock(admin))
        assert deletion.result() == 0

    assert "check_runs" in tables_with_rows_of(admin, tenant.organization_id)


def is_waiting_for_a_lock(admin: psycopg.Connection) -> bool:
    query = "SELECT FROM pg_stat_activity WHERE query = %s AND wait_event_type = 'Lock'"
    return admin.execute(query, [DELETE]).rowcount > 0


@pytest.mark.usefixtures("guest_accounts")
def test_guest_accounts_are_deleted_with_their_demo_or_without_one(
    admin: psycopg.Connection, worker_pool: ConnectionPool
) -> None:
    ended, running, normal = (create_tenant(admin, name) for name in ("Ended", "Running", "Normal"))
    end(admin, ended.organization_id, "2 hours")
    end(admin, running.organization_id, "-1 hour")
    new, abandoned, person = uuid4(), uuid4(), uuid4()
    for user_id, is_guest, age in (
        (ended.user_id, True, "26 hours"),
        (running.user_id, True, "26 hours"),
        # Its demo is about to be created.
        (new, True, "1 minute"),
        # Its demo could not be created.
        (abandoned, True, "26 hours"),
        (person, False, "26 hours"),
        (normal.user_id, False, "26 hours"),
    ):
        admin.execute(
            "INSERT INTO auth.users VALUES (%s, %s, now() - %s::interval)", [user_id, is_guest, age]
        )

    delete_ended(worker_pool)

    left = {user_id for (user_id,) in admin.execute("SELECT id FROM auth.users").fetchall()}
    assert left == {running.user_id, new, person, normal.user_id}


@pytest.mark.parametrize(("role", "query"), [("api", DELETE), ("worker", CREATE)])
def test_each_role_can_do_only_its_own_part(
    api_url: str, worker_url: str, role: str, query: str
) -> None:
    url = {"api": api_url, "worker": worker_url}[role]
    with (
        create_pool(url, max_size=1) as pool,
        pytest.raises(errors.InsufficientPrivilege),
        user_transaction(pool, uuid4()) as connection,
    ):
        connection.execute(query.encode())


@pytest.mark.parametrize(("path", "sample"), [(None, None), ("a/b.pdf", "expired")])
def test_a_certificate_is_either_a_file_or_a_sample(
    admin: psycopg.Connection, tenant: Tenant, path: str | None, sample: str | None
) -> None:
    with pytest.raises(errors.CheckViolation):
        admin.execute(
            """
            INSERT INTO app.certificates (organization_id, vendor_id, storage_path, sample, sha256)
            VALUES (%s, %s, %s, %s, repeat('a', 64))
            """,
            [tenant.organization_id, tenant.vendor_id, path, sample],
        )
