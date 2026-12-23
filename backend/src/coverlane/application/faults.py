"""Faults that a visitor can cause on purpose, once per run, to watch it recover.

See docs/adr/0020-break-a-run-on-purpose.md.
"""

from enum import StrEnum

import psycopg

from coverlane.application.audit import SYSTEM, record_event
from coverlane.application.jobs import MAX_ATTEMPTS, ClaimedJob, require_lease


class Fault(StrEnum):
    PDF_TIMEOUT = "pdf_timeout"
    DAMAGED_REPLY = "damaged_reply"
    WORKER_CRASH = "worker_crash"
    LOST_EMAIL_REPLY = "lost_email_reply"


def take_fault(connection: psycopg.Connection, job: ClaimedJob, fault: Fault) -> bool:
    """Say whether this fault should happen to the run now. It is true only once."""
    require_lease(connection, job)
    # Then the run could not recover.
    if job.attempt >= MAX_ATTEMPTS:
        return False
    run = connection.execute(
        """
        UPDATE app.check_runs SET fault_happened_at = now()
        WHERE organization_id = %s AND id = %s AND fault = %s AND fault_happened_at IS NULL
        """,
        [job.organization_id, job.check_run_id, fault],
    )
    if run.rowcount == 0:
        return False
    record_event(
        connection, job.organization_id, job.check_run_id, actor=SYSTEM, action="fault_happened"
    )
    return True


def record_continued(connection: psycopg.Connection, job: ClaimedJob) -> None:
    """Record that a broken run goes on. Does nothing for other runs."""
    require_lease(connection, job)
    broken = connection.execute(
        """
        SELECT FROM app.check_runs
        WHERE organization_id = %s AND id = %s AND fault_happened_at IS NOT NULL
        """,
        [job.organization_id, job.check_run_id],
    ).fetchone()
    if broken is not None:
        record_event(
            connection, job.organization_id, job.check_run_id, actor=SYSTEM, action="run_continued"
        )
