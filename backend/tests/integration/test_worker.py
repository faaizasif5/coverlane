import os
import signal
import subprocess
import sys
import time
from datetime import timedelta
from threading import Event, Thread
from uuid import UUID

import psycopg
import pytest
from crashes import SAVES_BEFORE_RULES
from processes import (
    REAL_WORKER,
    TEST_WORKER,
    UNREACHABLE_SERVICES,
    kill_worker_after,
    process,
    wait_until,
)
from psycopg_pool import ConnectionPool
from recorded import run_check
from runs import IN_FORCE, add_job, add_run
from tenants import Tenant, create_tenant

from coverlane.application.checks import finish_check
from coverlane.application.jobs import MAX_ATTEMPTS, ClaimedJob
from coverlane.infrastructure.database import create_pool
from coverlane.logging import configure_logging
from coverlane.worker import runner
from coverlane.worker.runner import JobOutcome, Worker


@pytest.fixture
def run_id(admin: psycopg.Connection, tenant: Tenant) -> UUID:
    """A run without issues whose job is waiting in the queue."""
    run_id = add_run(admin, tenant, as_of=IN_FORCE)
    add_job(admin, tenant, run_id)
    return run_id


def state(admin: psycopg.Connection, run_id: UUID) -> tuple[str, str, int]:
    row = admin.execute(
        """
        SELECT run.status, job.status, job.attempts
        FROM app.check_runs AS run
        JOIN app.jobs AS job ON job.check_run_id = run.id
        WHERE run.id = %s
        """,
        [run_id],
    ).fetchone()
    assert row is not None
    return row


def events(admin: psycopg.Connection, run_id: UUID) -> list[str]:
    rows = admin.execute(
        "SELECT action FROM app.audit_events WHERE check_run_id = %s AND actor = 'system'", [run_id]
    ).fetchall()
    return [action for (action,) in rows]


def test_a_job_is_run_once_and_completed(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID
) -> None:
    worker = Worker(worker_pool, run_check)

    assert worker.run_next_job() is True
    assert worker.run_next_job() is False

    assert state(admin, run_id) == ("completed", "completed", 1)
    assert events(admin, run_id) == ["certificate_evaluated", "check_completed"]


def test_repeating_a_finished_job_changes_nothing(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID
) -> None:
    def finish_twice(connection: psycopg.Connection, job: ClaimedJob) -> None:
        finish_check(connection, job)
        finish_check(connection, job)

    Worker(worker_pool, lambda _pool, _job: finish_twice).run_next_job()

    assert state(admin, run_id) == ("completed", "completed", 1)
    assert events(admin, run_id) == ["check_completed"]


def test_the_run_status_and_its_job_are_saved_together(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID
) -> None:
    """Otherwise a person could act on a paused run while its job is still active."""

    def finish_then_crash(connection: psycopg.Connection, job: ClaimedJob) -> None:
        finish_check(connection, job)
        raise psycopg.OperationalError

    with pytest.raises(psycopg.OperationalError):
        Worker(worker_pool, lambda _pool, _job: finish_then_crash).run_next_job()
    assert state(admin, run_id) == ("queued", "running", 1)
    assert events(admin, run_id) == []

    admin.execute("UPDATE app.jobs SET lease_expires_at = now() WHERE status = 'running'")
    Worker(worker_pool, run_check).run_next_job()
    assert state(admin, run_id) == ("completed", "completed", 2)


def test_a_job_that_keeps_failing_is_retried_and_then_given_up(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    run_id: UUID,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def fail(pool: ConnectionPool, job: ClaimedJob) -> JobOutcome:
        raise ValueError("Acme Roofing policy GL-1")

    configure_logging("INFO")
    worker = Worker(worker_pool, fail)

    for attempt in range(1, MAX_ATTEMPTS):
        worker.run_next_job()
        assert state(admin, run_id) == ("queued", "queued", attempt)
        admin.execute("UPDATE app.jobs SET available_at = now() WHERE status = 'queued'")
    worker.run_next_job()

    assert state(admin, run_id) == ("failed", "failed", MAX_ATTEMPTS)
    assert events(admin, run_id) == ["check_failed"]
    logs = capsys.readouterr().out
    assert "ValueError" in logs
    assert str(run_id) in logs
    assert "Acme" not in logs


def test_a_job_that_keeps_crashing_its_worker_is_given_up(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID
) -> None:
    admin.execute(
        "UPDATE app.jobs SET attempts = %s WHERE check_run_id = %s AND status = 'queued'",
        [MAX_ATTEMPTS, run_id],
    )

    Worker(worker_pool, run_check).run_next_job()

    assert state(admin, run_id) == ("failed", "failed", MAX_ATTEMPTS + 1)


def test_giving_up_does_not_undo_a_run_that_already_finished(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID
) -> None:
    """The last allowed attempt can finish the run, then crash before completing its job."""
    admin.execute(
        "UPDATE app.jobs SET attempts = %s WHERE check_run_id = %s AND status = 'queued'",
        [MAX_ATTEMPTS, run_id],
    )
    admin.execute("UPDATE app.check_runs SET status = 'completed' WHERE id = %s", [run_id])

    Worker(worker_pool, run_check).run_next_job()

    assert state(admin, run_id) == ("completed", "failed", MAX_ATTEMPTS + 1)
    assert events(admin, run_id) == []


def test_the_lease_is_renewed_while_a_long_job_runs(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID
) -> None:
    lease = timedelta(seconds=1)
    taken_over: list[bool] = []

    def outlast_the_lease(pool: ConnectionPool, job: ClaimedJob) -> JobOutcome:
        time.sleep(2)
        taken_over.append(Worker(worker_pool, run_check, lease=lease).run_next_job())
        return run_check(pool, job)

    Worker(worker_pool, outlast_the_lease, lease=lease).run_next_job()

    assert taken_over == [False]
    assert state(admin, run_id) == ("completed", "completed", 1)


def test_a_worker_that_lost_its_lease_changes_nothing(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID
) -> None:
    def lose_the_lease(pool: ConnectionPool, job: ClaimedJob) -> JobOutcome:
        admin.execute(
            "UPDATE app.jobs SET lease_token = gen_random_uuid(), attempts = 2 WHERE id = %s",
            [job.id],
        )
        return run_check(pool, job)

    assert Worker(worker_pool, lose_the_lease).run_next_job() is True

    assert state(admin, run_id) == ("queued", "running", 2)
    assert events(admin, run_id) == []


def test_the_worker_keeps_polling_while_the_database_is_down(
    capfd: pytest.CaptureFixture[str],
) -> None:
    configure_logging("INFO")
    stop = Event()
    # Nothing listens on port 1, so connections are refused.
    with create_pool("postgresql://user:hidden@127.0.0.1:1/app", max_size=1) as pool:
        pool.timeout = 0.2
        worker = Worker(pool, run_check, poll_interval_seconds=0.1)
        thread = Thread(target=worker.run, args=[stop])
        thread.start()
        time.sleep(1)
        still_running = thread.is_alive()
        stop.set()
        thread.join(timeout=10)

    assert still_running
    assert not thread.is_alive()
    output = capfd.readouterr()
    assert "database_unreachable" in output.out
    assert "127.0.0.1" not in output.out + output.err


def test_a_killed_workers_job_is_finished_by_another_worker(
    admin: psycopg.Connection, worker_url: str, run_id: UUID
) -> None:
    kill_worker_after(SAVES_BEFORE_RULES + 1, worker_url)
    assert state(admin, run_id) == ("queued", "running", 1)

    with process([*TEST_WORKER, worker_url]):
        wait_until(lambda: state(admin, run_id) == ("completed", "completed", 2))

    assert events(admin, run_id) == ["certificate_evaluated", "check_completed"]


def test_the_worker_command_runs_queued_jobs(
    admin: psycopg.Connection, worker_url: str, run_id: UUID
) -> None:
    with process(REAL_WORKER, WORKER_DATABASE_URL=worker_url):
        wait_until(lambda: state(admin, run_id) == ("completed", "completed", 1))


def test_an_unexpected_crash_is_logged_without_the_error_message(api_url: str) -> None:
    # The API's role may not read jobs, so the first claim fails in a way that retrying cannot fix.
    result = subprocess.run(  # noqa: S603
        REAL_WORKER,
        env=os.environ | UNREACHABLE_SERVICES | {"WORKER_DATABASE_URL": api_url},
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )

    assert result.returncode == 1
    assert "worker_crashed" in result.stdout
    assert "InsufficientPrivilege" in result.stdout
    assert "claim_job" in result.stdout
    assert "permission denied" not in result.stdout + result.stderr


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot send SIGTERM. CI runs this.")
def test_the_worker_command_stops_cleanly_when_asked(worker_url: str) -> None:
    with process(REAL_WORKER, WORKER_DATABASE_URL=worker_url) as worker:
        assert worker.stdout is not None
        assert "worker_started" in worker.stdout.readline()
        worker.send_signal(signal.SIGTERM)
        assert worker.wait(timeout=10) == 0


@pytest.mark.parametrize("deletion_fails", [False, True])
def test_a_running_worker_deletes_ended_demos_and_still_runs_jobs(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    run_id: UUID,
    monkeypatch: pytest.MonkeyPatch,
    deletion_fails: bool,
) -> None:
    demo = create_tenant(admin, "Ended demo")
    admin.execute(
        "UPDATE app.organizations SET ends_at = now() - interval '2 hours' WHERE id = %s",
        [demo.organization_id],
    )
    if deletion_fails:

        def fail(_connection: psycopg.Connection) -> int:
            raise psycopg.errors.ForeignKeyViolation

        monkeypatch.setattr(runner, "delete_ended_demos", fail)
    stop = Event()
    thread = Thread(
        target=Worker(worker_pool, run_check, poll_interval_seconds=0.05).run, args=[stop]
    )

    thread.start()
    try:
        wait_until(lambda: state(admin, run_id)[0] == "completed")
    finally:
        stop.set()
        thread.join()

    left = admin.execute("SELECT id FROM app.organizations WHERE name = 'Ended demo'").fetchall()
    assert bool(left) is deletion_fails
