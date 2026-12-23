"""A job queue in Postgres. See docs/adr/0002-postgres-job-queue.md."""

from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

import psycopg
from psycopg.rows import class_row

from coverlane.application.audit import SYSTEM, record_event

MAX_ATTEMPTS = 5
_FIRST_RETRY_DELAY = timedelta(seconds=5)
_MAX_RETRY_DELAY = timedelta(minutes=5)


class LeaseLostError(Exception):
    """Another worker owns this job now, or it has already finished."""


@dataclass(frozen=True)
class ClaimedJob:
    id: UUID
    organization_id: UUID
    check_run_id: UUID
    attempt: int
    lease_token: UUID


def enqueue_job(connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID) -> None:
    connection.execute(
        "INSERT INTO app.jobs (organization_id, check_run_id) VALUES (%s, %s)",
        [organization_id, check_run_id],
    )


def claim_job(connection: psycopg.Connection, owner: str, lease: timedelta) -> ClaimedJob | None:
    """Take the oldest job that is waiting or whose worker stopped renewing its lease.

    This is the one query that runs without an organization, because the job decides which it is.
    """
    with connection.cursor(row_factory=class_row(ClaimedJob)) as cursor:
        return cursor.execute(
            """
            UPDATE app.jobs
            SET status = 'running', attempts = attempts + 1, lease_owner = %s,
                lease_token = gen_random_uuid(), lease_expires_at = now() + %s
            WHERE id = (
              SELECT id FROM app.jobs
              WHERE (status = 'queued' AND available_at <= now())
                 OR (status = 'running' AND lease_expires_at <= now())
              ORDER BY available_at
              LIMIT 1
              FOR UPDATE SKIP LOCKED
            )
            RETURNING id, organization_id, check_run_id, attempts AS attempt, lease_token
            """,
            [owner, lease],
        ).fetchone()


def require_lease(connection: psycopg.Connection, job: ClaimedJob) -> None:
    """Call this first in every transaction that writes on behalf of a job.

    It locks the job, so no other worker can take it over until the transaction ends. It also
    fails if the transaction has not set the job's organization, since its writes would be lost.
    """
    held = connection.execute(
        """
        SELECT FROM app.jobs
        WHERE organization_id = %s AND organization_id = app.current_organization_id()
          AND id = %s AND lease_token = %s
        FOR UPDATE
        """,
        [job.organization_id, job.id, job.lease_token],
    ).fetchone()
    if held is None:
        raise LeaseLostError


def renew_lease(connection: psycopg.Connection, job: ClaimedJob, lease: timedelta) -> None:
    require_lease(connection, job)
    connection.execute(
        "UPDATE app.jobs SET lease_expires_at = now() + %s WHERE organization_id = %s AND id = %s",
        [lease, job.organization_id, job.id],
    )


def complete_job(connection: psycopg.Connection, job: ClaimedJob) -> None:
    require_lease(connection, job)
    _release(connection, job, status="completed")


def retry_job(connection: psycopg.Connection, job: ClaimedJob) -> None:
    """Return the job to the queue, waiting longer after each attempt."""
    require_lease(connection, job)
    _release(connection, job, status="queued", delay=retry_delay(job.attempt))


def fail_job(connection: psycopg.Connection, job: ClaimedJob, *, reason: str | None = None) -> None:
    """Give up on the job, and mark its run as failed unless an attempt already finished it.

    The reason is a fixed code, never the text of an error.
    """
    require_lease(connection, job)
    _release(connection, job, status="failed")
    run = connection.execute(
        """
        UPDATE app.check_runs SET status = 'failed', failure_reason = %s
        WHERE organization_id = %s AND id = %s AND status = 'queued'
        """,
        [reason, job.organization_id, job.check_run_id],
    )
    if run.rowcount > 0:
        record_event(
            connection, job.organization_id, job.check_run_id, actor=SYSTEM, action="check_failed"
        )


def retry_delay(attempt: int) -> timedelta:
    # The exponent is capped because a very large one overflows timedelta.
    return min(_FIRST_RETRY_DELAY * 2 ** min(attempt - 1, 10), _MAX_RETRY_DELAY)


def _release(
    connection: psycopg.Connection,
    job: ClaimedJob,
    *,
    status: str,
    delay: timedelta = timedelta(0),
) -> None:
    connection.execute(
        """
        UPDATE app.jobs
        SET status = %s, available_at = now() + %s,
            lease_owner = NULL, lease_token = NULL, lease_expires_at = NULL
        WHERE organization_id = %s AND id = %s
        """,
        [status, delay, job.organization_id, job.id],
    )
