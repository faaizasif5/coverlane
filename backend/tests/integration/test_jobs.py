from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from typing import Any
from uuid import UUID

import psycopg
import pytest
from psycopg import errors
from psycopg_pool import ConnectionPool
from tenants import Tenant, create_tenant

from coverlane.application.jobs import (
    ClaimedJob,
    LeaseLostError,
    claim_job,
    complete_job,
    fail_job,
    renew_lease,
    require_lease,
    retry_job,
)
from coverlane.infrastructure.database import organization_transaction

LEASE = timedelta(minutes=1)


def add_job(admin: psycopg.Connection, tenant: Tenant) -> UUID:
    row = admin.execute(
        """
        WITH run AS (
          INSERT INTO app.check_runs (organization_id, certificate_id, requirement_set_id, as_of)
          VALUES (%s, %s, %s, '2027-01-15') RETURNING organization_id, id
        )
        INSERT INTO app.jobs (organization_id, check_run_id)
        SELECT organization_id, id FROM run RETURNING id
        """,
        [tenant.organization_id, tenant.certificate_id, tenant.requirement_set_id],
    ).fetchone()
    assert row is not None
    return row[0]


def claim(pool: ConnectionPool, owner: str = "worker-1") -> ClaimedJob | None:
    with pool.connection() as connection:
        return claim_job(connection, owner, LEASE)


def claim_existing(pool: ConnectionPool, owner: str = "worker-1") -> ClaimedJob:
    job = claim(pool, owner)
    assert job is not None
    return job


def renew(connection: psycopg.Connection, job: ClaimedJob) -> None:
    renew_lease(connection, job, LEASE)


def expire_lease(admin: psycopg.Connection, job_id: UUID) -> None:
    admin.execute(
        "UPDATE app.jobs SET lease_expires_at = now() - interval '1 second' WHERE id = %s",
        [job_id],
    )


def job_state(admin: psycopg.Connection, job_id: UUID) -> tuple[Any, ...]:
    row = admin.execute(
        "SELECT status, attempts, lease_owner, lease_token FROM app.jobs WHERE id = %s", [job_id]
    ).fetchone()
    assert row is not None
    return row


def test_a_claimed_job_is_leased_and_hidden_from_other_workers(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    job_id = add_job(admin, tenant)

    job = claim_existing(worker_pool)

    assert (job.id, job.organization_id, job.attempt) == (job_id, tenant.organization_id, 1)
    assert job_state(admin, job_id) == ("running", 1, "worker-1", job.lease_token)
    assert claim(worker_pool, "worker-2") is None


def test_each_job_is_claimed_once_when_many_workers_compete(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    expected = {add_job(admin, tenant) for _ in range(40)}

    def claim_until_empty(worker: int) -> list[UUID]:
        claimed: list[UUID] = []
        while job := claim(worker_pool, f"worker-{worker}"):
            claimed.append(job.id)
        return claimed

    with ThreadPoolExecutor(max_workers=5) as threads:
        claimed = [job_id for ids in threads.map(claim_until_empty, range(5)) for job_id in ids]

    assert len(claimed) == 40
    assert set(claimed) == expected


def test_after_claiming_a_worker_sees_only_that_organizations_jobs(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    other = create_tenant(admin, "Other")
    add_job(admin, tenant)
    add_job(admin, other)

    with organization_transaction(worker_pool, tenant.organization_id) as connection:
        visible = connection.execute("SELECT DISTINCT organization_id FROM app.jobs").fetchall()

    assert visible == [(tenant.organization_id,)]


def test_a_run_has_at_most_one_active_job(admin: psycopg.Connection, tenant: Tenant) -> None:
    add = "INSERT INTO app.jobs (organization_id, check_run_id) VALUES (%s, %s)"
    admin.execute(add, [tenant.organization_id, tenant.check_run_id])

    with pytest.raises(errors.UniqueViolation):
        admin.execute(add, [tenant.organization_id, tenant.check_run_id])


def test_renewing_extends_the_lease(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    job_id = add_job(admin, tenant)
    job = claim_existing(worker_pool)
    expire_lease(admin, job_id)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        renew_lease(connection, job, LEASE)

    assert claim(worker_pool, "worker-2") is None


def test_an_expired_lease_lets_another_worker_take_over(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    job_id = add_job(admin, tenant)
    first = claim_existing(worker_pool)
    expire_lease(admin, job_id)

    second = claim_existing(worker_pool, "worker-2")

    assert (second.id, second.attempt) == (job_id, 2)
    assert second.lease_token != first.lease_token


@pytest.mark.parametrize(
    "action",
    [
        require_lease,
        complete_job,
        retry_job,
        fail_job,
        renew,
    ],
    ids=["write", "complete", "retry", "fail", "renew"],
)
def test_a_stale_worker_cannot_act_on_a_job_it_lost(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    tenant: Tenant,
    action: Callable[[psycopg.Connection, ClaimedJob], None],
) -> None:
    job_id = add_job(admin, tenant)
    stale = claim_existing(worker_pool)
    expire_lease(admin, job_id)
    current = claim_existing(worker_pool, "worker-2")

    with (
        pytest.raises(LeaseLostError),
        organization_transaction(worker_pool, stale.organization_id) as connection,
    ):
        action(connection, stale)

    assert job_state(admin, job_id) == ("running", 2, "worker-2", current.lease_token)


def test_a_job_cannot_be_taken_over_while_its_worker_is_writing(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    job_id = add_job(admin, tenant)
    job = claim_existing(worker_pool)
    expire_lease(admin, job_id)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        require_lease(connection, job)
        assert claim(worker_pool, "worker-2") is None

    assert claim_existing(worker_pool, "worker-2").attempt == 2


def test_a_job_cannot_be_written_to_without_its_organization(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    add_job(admin, tenant)
    job = claim_existing(worker_pool)

    with pytest.raises(LeaseLostError), worker_pool.connection() as connection:
        require_lease(connection, job)


@pytest.mark.parametrize("status", ["queued", "completed", "failed"])
def test_without_an_organization_a_worker_can_only_claim(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant, status: str
) -> None:
    add_job(admin, tenant)
    claim_existing(worker_pool)

    with (
        pytest.raises(errors.InsufficientPrivilege, match="row-level security"),
        worker_pool.connection() as connection,
    ):
        connection.execute(
            """
            UPDATE app.jobs
            SET status = %s, lease_owner = NULL, lease_token = NULL, lease_expires_at = NULL
            WHERE status = 'running'
            """,
            [status],
        )


def test_a_completed_job_is_not_claimed_again(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    job_id = add_job(admin, tenant)
    job = claim_existing(worker_pool)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        complete_job(connection, job)

    assert job_state(admin, job_id) == ("completed", 1, None, None)
    assert claim(worker_pool) is None


def test_a_retried_job_waits_before_it_can_be_claimed(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    job_id = add_job(admin, tenant)
    job = claim_existing(worker_pool)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        retry_job(connection, job)

    assert job_state(admin, job_id) == ("queued", 1, None, None)
    assert claim(worker_pool) is None
    admin.execute("UPDATE app.jobs SET available_at = now() WHERE id = %s", [job_id])
    assert claim_existing(worker_pool).attempt == 2


def test_failing_a_job_also_fails_its_run_and_records_it(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    job_id = add_job(admin, tenant)
    job = claim_existing(worker_pool)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        fail_job(connection, job)

    assert job_state(admin, job_id) == ("failed", 1, None, None)
    run = admin.execute(
        "SELECT status FROM app.check_runs WHERE id = %s", [job.check_run_id]
    ).fetchone()
    assert run == ("failed",)
    events = admin.execute(
        "SELECT actor, action FROM app.audit_events WHERE check_run_id = %s", [job.check_run_id]
    ).fetchall()
    assert events == [("system", "check_failed")]
