import os
import socket
from collections.abc import Callable, Generator
from contextlib import contextmanager
from contextvars import copy_context
from datetime import timedelta
from functools import partial
from threading import Event, Thread
from time import monotonic

import psycopg
import structlog
from psycopg_pool import ConnectionPool

from coverlane.application.demos import delete_ended_demos
from coverlane.application.errors import CheckError
from coverlane.application.jobs import (
    MAX_ATTEMPTS,
    ClaimedJob,
    LeaseLostError,
    claim_job,
    complete_job,
    fail_job,
    renew_lease,
    retry_job,
)
from coverlane.infrastructure.database import organization_transaction
from coverlane.worker.faults import SimulatedCrashError
from coverlane.workflow.graph import StepFailedError

# Saves the state a job leaves its run in, in the same transaction that completes the job.
JobOutcome = Callable[[psycopg.Connection, ClaimedJob], None]

# Does the work of one job. It must be safe to run again after a crash at any point.
JobHandler = Callable[[ConnectionPool, ClaimedJob], JobOutcome]

_SECONDS_BETWEEN_DELETIONS = 600
# A visitor is watching (ADR 20).
_LEASE_AFTER_SIMULATED_CRASH = timedelta(seconds=10)

_logger = structlog.get_logger(__name__)


class Worker:
    """Runs one job at a time.

    The pool needs three connections: for the job, its saved progress and its lease.
    """

    def __init__(
        self,
        pool: ConnectionPool,
        handler: JobHandler,
        *,
        lease: timedelta = timedelta(seconds=60),
        poll_interval_seconds: float = 1,
    ) -> None:
        self._pool = pool
        self._handler = handler
        self._lease = lease
        self._poll_interval_seconds = poll_interval_seconds
        self._name = f"{socket.gethostname()}:{os.getpid()}"

    def run(self, stop: Event) -> None:
        """Run jobs until asked to stop, finishing the current one first."""
        next_deletion = monotonic()
        while not stop.is_set():
            if monotonic() >= next_deletion:
                self._delete_ended_demos()
                next_deletion = monotonic() + _SECONDS_BETWEEN_DELETIONS
            try:
                found_job = self.run_next_job()
            except psycopg.OperationalError as error:
                # An interrupted job is claimed again once its lease expires.
                _logger.warning("database_unreachable", error_type=type(error).__name__)
                found_job = False
            if not found_job:
                stop.wait(self._poll_interval_seconds)

    def _delete_ended_demos(self) -> None:
        try:
            with self._pool.connection() as connection:
                deleted = delete_ended_demos(connection)
        except psycopg.Error as error:
            # Nobody can use an ended demo, so this can wait. Checks cannot.
            _logger.error("demo_deletion_failed", error_type=type(error).__name__)
            return
        if deleted:
            _logger.info("demos_deleted", count=deleted)

    def run_next_job(self) -> bool:
        """Claim and run one job. Return False if none is ready."""
        with self._pool.connection() as connection:
            job = claim_job(connection, self._name, self._lease)
        if job is None:
            return False

        with structlog.contextvars.bound_contextvars(
            organization_id=str(job.organization_id),
            run_id=str(job.check_run_id),
            attempt=job.attempt,
        ):
            try:
                self._work_on(job)
            except LeaseLostError:
                _logger.warning("job_lease_lost")
            except SimulatedCrashError:
                self._abandon(job)
        return True

    def _work_on(self, job: ClaimedJob) -> None:
        # Earlier attempts killed their worker, so they never reached the error handling below.
        if job.attempt > MAX_ATTEMPTS:
            self._settle(job, fail_job)
            _logger.error("job_failed", reason="too_many_attempts")
            return

        _logger.info("job_started")
        try:
            with self._lease_renewed(job):
                outcome = self._handler(self._pool, job)
        except LeaseLostError:
            raise
        except Exception as error:  # noqa: BLE001 - most failures are retried, then given up
            # Only the type: the message could contain customer data.
            known = isinstance(error, CheckError | StepFailedError)
            error_type = str(error) if known else type(error).__name__
            reason = error.reason if isinstance(error, CheckError) else None
            can_retry = not isinstance(error, CheckError) or error.can_retry
            if job.attempt == MAX_ATTEMPTS or not can_retry:
                self._settle(job, partial(fail_job, reason=reason))
                _logger.error("job_failed", error_type=error_type)
            else:
                self._settle(job, retry_job)
                _logger.warning("job_will_retry", error_type=error_type)
        else:
            self._settle(job, outcome, complete_job)
            _logger.info("job_completed")

    def _abandon(self, job: ClaimedJob) -> None:
        """Leave the job as a killed worker would, but let its lease end soon."""
        with organization_transaction(self._pool, job.organization_id) as connection:
            renew_lease(connection, job, _LEASE_AFTER_SIMULATED_CRASH)
        _logger.warning("job_abandoned_on_purpose")

    def _settle(self, job: ClaimedJob, *steps: JobOutcome) -> None:
        with organization_transaction(self._pool, job.organization_id) as connection:
            for step in steps:
                step(connection, job)

    @contextmanager
    def _lease_renewed(self, job: ClaimedJob) -> Generator[None]:
        finished = Event()
        # Copying the context keeps the run ID in the thread's logs.
        thread = Thread(
            target=copy_context().run, args=[self._renew_until, finished, job], daemon=True
        )
        thread.start()
        try:
            yield
        finally:
            finished.set()
            thread.join()

    def _renew_until(self, finished: Event, job: ClaimedJob) -> None:
        while not finished.wait(self._lease.total_seconds() / 3):
            try:
                with organization_transaction(self._pool, job.organization_id) as connection:
                    renew_lease(connection, job, self._lease)
            except LeaseLostError:
                # The handler cannot be interrupted, but its next write will be refused.
                return
            except psycopg.Error as error:
                _logger.warning("lease_renewal_failed", error_type=type(error).__name__)
