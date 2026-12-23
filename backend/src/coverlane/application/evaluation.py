from datetime import date

import psycopg

from coverlane.application.audit import SYSTEM, record_event
from coverlane.application.fields import find_confirmed_fields
from coverlane.application.jobs import ClaimedJob, require_lease
from coverlane.domain.rules import Expected, Finding, Requirements, check_certificate


def evaluate_certificate(connection: psycopg.Connection, job: ClaimedJob) -> bool:
    """Save the findings of the job's run and return whether any is an issue. Safe to repeat."""
    require_lease(connection, job)
    fields = find_confirmed_fields(connection, job)
    assert fields is not None  # noqa: S101 - the workflow waits for them first
    expected, as_of = _what_to_expect(connection, job)
    saved = [
        _save_finding(connection, job, finding)
        for finding in check_certificate(fields, expected, as_of)
    ]
    if any(saved):
        record_event(
            connection,
            job.organization_id,
            job.check_run_id,
            actor=SYSTEM,
            action="certificate_evaluated",
        )
    return _has_issues(connection, job)


def _save_finding(connection: psycopg.Connection, job: ClaimedJob, finding: Finding) -> bool:
    """Return whether the finding is new. An earlier one for the same rule stays as it is."""
    saved = connection.execute(
        """
        INSERT INTO app.findings (organization_id, check_run_id, rule, outcome, reason, fields)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (organization_id, check_run_id, rule) DO NOTHING
        """,
        [
            job.organization_id,
            job.check_run_id,
            finding.rule,
            finding.outcome,
            finding.reason,
            list(finding.fields),
        ],
    )
    return saved.rowcount > 0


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


def _what_to_expect(connection: psycopg.Connection, job: ClaimedJob) -> tuple[Expected, date]:
    row = connection.execute(
        """
        SELECT vendor.name, organization.name, run.as_of,
               requirements.general_liability_each_occurrence,
               requirements.general_liability_aggregate,
               requirements.auto_liability,
               requirements.additional_insured
        FROM app.check_runs AS run
        JOIN app.organizations AS organization ON organization.id = run.organization_id
        JOIN app.requirement_sets AS requirements
          ON requirements.organization_id = run.organization_id
          AND requirements.id = run.requirement_set_id
        JOIN app.certificates AS certificate
          ON certificate.organization_id = run.organization_id
          AND certificate.id = run.certificate_id
        JOIN app.vendors AS vendor
          ON vendor.organization_id = certificate.organization_id
          AND vendor.id = certificate.vendor_id
        WHERE run.organization_id = %s AND run.id = %s
        """,
        [job.organization_id, job.check_run_id],
    ).fetchone()
    assert row is not None  # noqa: S101 - foreign keys guarantee every row
    vendor_name, organization_name, as_of, per_occurrence, aggregate, auto, additional = row
    requirements = Requirements(
        general_liability_each_occurrence=per_occurrence,
        general_liability_aggregate=aggregate,
        auto_liability=auto,
        additional_insured=additional,
    )
    return Expected(vendor_name, organization_name, requirements), as_of
