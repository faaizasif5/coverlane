import psycopg

from coverlane.application.audit import SYSTEM, record_event
from coverlane.application.jobs import ClaimedJob, require_lease

_SUBJECT = "Your insurance certificate needs an update"
# Fixed wording until an LLM writes the draft.
_BODY = """Hello,

We checked your insurance certificate and found the following:

{issues}

Please send us an updated certificate.
"""


def draft_email(connection: psycopg.Connection, job: ClaimedJob) -> None:
    """Save the first draft of the email about the run's issues. Safe to repeat."""
    require_lease(connection, job)
    issues = connection.execute(
        """
        SELECT reason FROM app.findings
        WHERE organization_id = %s AND check_run_id = %s AND outcome = 'issue'
        ORDER BY rule
        """,
        [job.organization_id, job.check_run_id],
    ).fetchall()
    saved = connection.execute(
        """
        INSERT INTO app.email_drafts (organization_id, check_run_id, version, subject, body)
        VALUES (%s, %s, 1, %s, %s)
        ON CONFLICT (organization_id, check_run_id, version) DO NOTHING
        """,
        [
            job.organization_id,
            job.check_run_id,
            _SUBJECT,
            _BODY.format(issues="\n".join(f"- {reason}" for (reason,) in issues)),
        ],
    )
    if saved.rowcount > 0:
        record_event(
            connection, job.organization_id, job.check_run_id, actor=SYSTEM, action="email_drafted"
        )
