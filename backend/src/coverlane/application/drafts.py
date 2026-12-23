"""Saves the email to the vendor about a run's issues, for a person to approve."""

from enum import StrEnum

import psycopg

from coverlane.application.audit import SYSTEM, record_event
from coverlane.application.email_writer import Brief, Email
from coverlane.application.jobs import ClaimedJob, require_lease
from coverlane.domain.rules import Rule


class Writer(StrEnum):
    LLM = "llm"
    # The LLM, earlier, for a sample.
    SAVED = "saved"
    STANDARD = "standard"
    # Edited while approving it.
    PERSON = "person"


def undrafted_brief(connection: psycopg.Connection, job: ClaimedJob) -> Brief | None:
    """Return what the email must say, or None if the run already has a draft."""
    require_lease(connection, job)
    row = connection.execute(
        """
        SELECT vendor.name, organization.name, ARRAY(
          SELECT finding.reason FROM app.findings AS finding
          WHERE finding.organization_id = run.organization_id
            AND finding.check_run_id = run.id AND finding.outcome = 'issue'
          ORDER BY array_position(%s::text[], finding.rule)
        )
        FROM app.check_runs AS run
        JOIN app.organizations AS organization ON organization.id = run.organization_id
        JOIN app.certificates AS certificate
          ON certificate.organization_id = run.organization_id
          AND certificate.id = run.certificate_id
        JOIN app.vendors AS vendor
          ON vendor.organization_id = certificate.organization_id
          AND vendor.id = certificate.vendor_id
        WHERE run.organization_id = %s AND run.id = %s AND NOT EXISTS (
          SELECT FROM app.email_drafts AS draft
          WHERE draft.organization_id = run.organization_id AND draft.check_run_id = run.id
        )
        """,
        [list(Rule), job.organization_id, job.check_run_id],
    ).fetchone()
    if row is None:
        return None
    vendor_name, organization_name, issues = row
    return Brief(vendor_name, organization_name, tuple(issues))


def save_draft(
    connection: psycopg.Connection, job: ClaimedJob, email: Email, writer: Writer
) -> None:
    """Save the first draft of the run's email. If an earlier attempt already did, keep that one."""
    require_lease(connection, job)
    saved = connection.execute(
        """
        INSERT INTO app.email_drafts
          (organization_id, check_run_id, version, recipient, subject, body, written_by)
        SELECT run.organization_id, run.id, 1, vendor.contact_email, %s, %s, %s
        FROM app.check_runs AS run
        JOIN app.certificates AS certificate
          ON certificate.organization_id = run.organization_id
          AND certificate.id = run.certificate_id
        JOIN app.vendors AS vendor
          ON vendor.organization_id = certificate.organization_id
          AND vendor.id = certificate.vendor_id
        WHERE run.organization_id = %s AND run.id = %s
        ON CONFLICT (organization_id, check_run_id, version) DO NOTHING
        """,
        [email.subject, email.body, writer, job.organization_id, job.check_run_id],
    )
    if saved.rowcount > 0:
        record_event(
            connection, job.organization_id, job.check_run_id, actor=SYSTEM, action="email_drafted"
        )
