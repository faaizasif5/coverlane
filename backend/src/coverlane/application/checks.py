from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import class_row

from coverlane.application.audit import SYSTEM, record_event
from coverlane.application.faults import Fault
from coverlane.application.jobs import ClaimedJob, enqueue_job, require_lease
from coverlane.application.pdf import PdfProblem
from coverlane.application.requirements import RequirementsNotFoundError
from coverlane.application.samples import Sample
from coverlane.application.storage import FileProblem
from coverlane.application.vendors import VendorNotFoundError


class CheckNotFoundError(Exception):
    """The check does not exist in this organization."""


class CannotRetryError(Exception):
    """The check has not failed, would fail again because of its file, or was retried too often."""


class PreviousRunNotFoundError(Exception):
    """This vendor has no such run in this organization."""


# Each can use the LLM again, so without a limit they would get around the one on uploads.
MAX_RETRIES = 3

# Trying again cannot help, because the same file would be read.
_NEEDS_ANOTHER_FILE = frozenset[str]({*PdfProblem, FileProblem.MISSING, FileProblem.CHANGED})


@dataclass(frozen=True)
class NewCheck:
    vendor_id: UUID
    # None for a sample.
    storage_path: str | None
    sha256: str
    as_of: date
    actor: str
    # The run whose certificate this one corrects.
    previous_run_id: UUID | None = None
    sample: Sample | None = None
    # Only for a sample.
    fault: Fault | None = None


def start_check(connection: psycopg.Connection, organization_id: UUID, check: NewCheck) -> UUID:
    """Save a certificate and queue its check, in the caller's transaction."""
    supersedes_id = _earlier_certificate(connection, organization_id, check)
    certificate_id = uuid4()
    certificate = connection.execute(
        """
        INSERT INTO app.certificates
          (id, organization_id, vendor_id, storage_path, sample, sha256, supersedes_id)
        SELECT %s, organization_id, id, %s, %s, %s, %s FROM app.vendors
        WHERE organization_id = %s AND id = %s
        """,
        [
            certificate_id,
            check.storage_path,
            check.sample,
            check.sha256,
            supersedes_id,
            organization_id,
            check.vendor_id,
        ],
    )
    if certificate.rowcount == 0:
        raise VendorNotFoundError

    check_run_id = uuid4()
    # The run keeps these requirements, even if they change before its rules run (ADR 12).
    run = connection.execute(
        """
        INSERT INTO app.check_runs
          (id, organization_id, requirement_set_id, certificate_id, as_of, previous_run_id,
           fault)
        SELECT %s, organization_id, id, %s, %s, %s, %s FROM app.requirement_sets
        WHERE organization_id = %s ORDER BY version DESC LIMIT 1
        """,
        [
            check_run_id,
            certificate_id,
            check.as_of,
            check.previous_run_id,
            check.fault,
            organization_id,
        ],
    )
    if run.rowcount == 0:
        raise RequirementsNotFoundError
    enqueue_job(connection, organization_id, check_run_id)
    record_event(
        connection, organization_id, check_run_id, actor=check.actor, action="check_started"
    )
    return check_run_id


@dataclass(frozen=True)
class Check:
    id: UUID
    vendor_id: UUID
    status: str
    failure_reason: str | None
    as_of: date
    created_at: datetime
    # The check whose certificate this one corrects.
    previous_run_id: UUID | None
    requirement_set_id: UUID
    sample: Sample | None
    # How the visitor chose to break it (ADR 20).
    fault: Fault | None
    retries: int

    @property
    def can_retry(self) -> bool:
        return (
            self.status == "failed"
            and self.failure_reason not in _NEEDS_ANOTHER_FILE
            and self.retries < MAX_RETRIES
        )


def get_check(connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID) -> Check:
    with connection.cursor(row_factory=class_row(Check)) as cursor:
        check = cursor.execute(
            """
            SELECT run.id, certificate.vendor_id, run.status, run.failure_reason, run.as_of,
                   run.created_at, run.previous_run_id, run.requirement_set_id, run.fault,
                   certificate.sample,
                   (
                     SELECT count(*) FROM app.audit_events AS event
                     WHERE event.organization_id = run.organization_id
                       AND event.check_run_id = run.id AND event.action = 'check_retried'
                   ) AS retries
            FROM app.check_runs AS run
            JOIN app.certificates AS certificate
              ON certificate.organization_id = run.organization_id
              AND certificate.id = run.certificate_id
            WHERE run.organization_id = %s AND run.id = %s
            """,
            [organization_id, check_run_id],
        ).fetchone()
    if check is None:
        raise CheckNotFoundError
    return check


def vendor_checks(
    connection: psycopg.Connection, organization_id: UUID, vendor_id: UUID
) -> list[Check]:
    """Return the vendor's checks, newest first."""
    with connection.cursor(row_factory=class_row(Check)) as cursor:
        return cursor.execute(
            """
            SELECT run.id, certificate.vendor_id, run.status, run.failure_reason, run.as_of,
                   run.created_at, run.previous_run_id, run.requirement_set_id, run.fault,
                   certificate.sample,
                   (
                     SELECT count(*) FROM app.audit_events AS event
                     WHERE event.organization_id = run.organization_id
                       AND event.check_run_id = run.id AND event.action = 'check_retried'
                   ) AS retries
            FROM app.check_runs AS run
            JOIN app.certificates AS certificate
              ON certificate.organization_id = run.organization_id
              AND certificate.id = run.certificate_id
            WHERE run.organization_id = %s AND certificate.vendor_id = %s
            ORDER BY run.created_at DESC, run.id
            """,
            [organization_id, vendor_id],
        ).fetchall()


def latest_checks(connection: psycopg.Connection, organization_id: UUID) -> dict[UUID, Check]:
    """Return the newest check of each vendor that has one.

    A sample counts only for a vendor without uploaded certificates.
    """
    with connection.cursor(row_factory=class_row(Check)) as cursor:
        checks = cursor.execute(
            """
            SELECT DISTINCT ON (certificate.vendor_id)
                   run.id, certificate.vendor_id, run.status, run.failure_reason, run.as_of,
                   run.created_at, run.previous_run_id, run.requirement_set_id, run.fault,
                   certificate.sample,
                   (
                     SELECT count(*) FROM app.audit_events AS event
                     WHERE event.organization_id = run.organization_id
                       AND event.check_run_id = run.id AND event.action = 'check_retried'
                   ) AS retries
            FROM app.check_runs AS run
            JOIN app.certificates AS certificate
              ON certificate.organization_id = run.organization_id
              AND certificate.id = run.certificate_id
            WHERE run.organization_id = %s
            ORDER BY certificate.vendor_id, certificate.sample IS NOT NULL, run.created_at DESC,
                     run.id
            """,
            [organization_id],
        ).fetchall()
    return {check.vendor_id: check for check in checks}


def _earlier_certificate(
    connection: psycopg.Connection, organization_id: UUID, check: NewCheck
) -> UUID | None:
    if check.previous_run_id is None:
        return None
    certificate = connection.execute(
        """
        SELECT certificate.id FROM app.check_runs AS run
        JOIN app.certificates AS certificate
          ON certificate.organization_id = run.organization_id
          AND certificate.id = run.certificate_id
        WHERE run.organization_id = %s AND run.id = %s AND certificate.vendor_id = %s
        """,
        [organization_id, check.previous_run_id, check.vendor_id],
    ).fetchone()
    if certificate is None:
        raise PreviousRunNotFoundError
    return certificate[0]


def retry_check(
    connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID, *, actor: str
) -> None:
    """Queue a failed check again. It continues after the last step it finished."""
    if not get_check(connection, organization_id, check_run_id).can_retry:
        raise CannotRetryError
    # This also locks the run, so a second attempt waits here and is then refused.
    run = connection.execute(
        """
        UPDATE app.check_runs SET status = 'queued', failure_reason = NULL
        WHERE organization_id = %s AND id = %s AND status = 'failed'
        """,
        [organization_id, check_run_id],
    )
    if run.rowcount == 0:
        raise CannotRetryError
    enqueue_job(connection, organization_id, check_run_id)
    record_event(connection, organization_id, check_run_id, actor=actor, action="check_retried")


def finish_check(connection: psycopg.Connection, job: ClaimedJob) -> None:
    """Mark the job's run as completed. Safe to repeat."""
    _leave_queue(connection, job, status="completed", action="check_completed")


def request_confirmation(connection: psycopg.Connection, job: ClaimedJob) -> None:
    """Mark the job's run as waiting for a person to confirm its fields. Safe to repeat."""
    _leave_queue(connection, job, status="awaiting_confirmation", action="confirmation_requested")


def request_approval(connection: psycopg.Connection, job: ClaimedJob) -> None:
    """Mark the job's run as waiting for a person's decision. Safe to repeat."""
    _leave_queue(connection, job, status="awaiting_approval", action="approval_requested")


def _leave_queue(
    connection: psycopg.Connection, job: ClaimedJob, *, status: str, action: str
) -> None:
    require_lease(connection, job)
    run = connection.execute(
        """
        UPDATE app.check_runs SET status = %s
        WHERE organization_id = %s AND id = %s AND status = 'queued'
        """,
        [status, job.organization_id, job.check_run_id],
    )
    if run.rowcount > 0:
        record_event(connection, job.organization_id, job.check_run_id, actor=SYSTEM, action=action)
