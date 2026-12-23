from datetime import date

import psycopg

from coverlane.application.audit import SYSTEM, record_event
from coverlane.application.fields import find_confirmed_fields
from coverlane.application.jobs import ClaimedJob, require_lease
from coverlane.domain.certificate import FieldName
from coverlane.domain.rules import general_liability_in_force


def evaluate_certificate(connection: psycopg.Connection, job: ClaimedJob) -> bool:
    """Save the findings of the job's run and return whether any is an issue. Safe to repeat."""
    require_lease(connection, job)
    fields = find_confirmed_fields(connection, job)
    assert fields is not None  # noqa: S101 - the workflow waits for them first
    effective = fields[FieldName.GENERAL_LIABILITY_EFFECTIVE_DATE]
    expires = fields[FieldName.GENERAL_LIABILITY_EXPIRY_DATE]
    finding = general_liability_in_force(
        effective if isinstance(effective, date) else None,
        expires if isinstance(expires, date) else None,
        _as_of(connection, job),
    )
    saved = connection.execute(
        """
        INSERT INTO app.findings (organization_id, check_run_id, rule, outcome, reason)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (organization_id, check_run_id, rule) DO NOTHING
        """,
        [job.organization_id, job.check_run_id, finding.rule, finding.outcome, finding.reason],
    )
    if saved.rowcount > 0:
        record_event(
            connection,
            job.organization_id,
            job.check_run_id,
            actor=SYSTEM,
            action="certificate_evaluated",
        )
    return _has_issues(connection, job)


def _has_issues(connection: psycopg.Connection, job: ClaimedJob) -> bool:
    # Read back, because an earlier attempt may have saved a different result.
    issue = connection.execute(
        """
        SELECT FROM app.findings
        WHERE organization_id = %s AND check_run_id = %s AND outcome = 'issue' LIMIT 1
        """,
        [job.organization_id, job.check_run_id],
    ).fetchone()
    return issue is not None


def _as_of(connection: psycopg.Connection, job: ClaimedJob) -> date:
    row = connection.execute(
        "SELECT as_of FROM app.check_runs WHERE organization_id = %s AND id = %s",
        [job.organization_id, job.check_run_id],
    ).fetchone()
    assert row is not None  # noqa: S101 - a job's foreign key guarantees its run
    return row[0]
