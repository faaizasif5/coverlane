import psycopg

from coverlane.application.audit import SYSTEM, record_event
from coverlane.application.jobs import ClaimedJob, require_lease
from coverlane.domain.rules import Rule

_SUBJECT = "Your insurance certificate needs an update"
# Fixed wording until an LLM writes the draft.
_BODY = """Hello,

We checked your insurance certificate and found the following:

{issues}

Please send us an updated certificate.
"""


def draft_email(connection: psycopg.Connection, job: ClaimedJob) -> None:
    """Save the first draft of the email to the vendor about the run's issues. Safe to repeat."""
    require_lease(connection, job)
    issues = connection.execute(
        """
        SELECT reason FROM app.findings
        WHERE organization_id = %s AND check_run_id = %s AND outcome = 'issue'
        ORDER BY array_position(%s::text[], rule)
        """,
        [job.organization_id, job.check_run_id, list(Rule)],
    ).fetchall()
    saved = connection.execute(
        """
        INSERT INTO app.email_drafts
          (organization_id, check_run_id, version, recipient, subject, body)
        SELECT run.organization_id, run.id, 1, vendor.contact_email, %s, %s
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
        [
            _SUBJECT,
            _BODY.format(issues="\n".join(f"- {reason}" for (reason,) in issues)),
            job.organization_id,
            job.check_run_id,
        ],
    )
    if saved.rowcount > 0:
        record_event(
            connection, job.organization_id, job.check_run_id, actor=SYSTEM, action="email_drafted"
        )
