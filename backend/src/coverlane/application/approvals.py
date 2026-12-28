from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

import psycopg

from coverlane.application.audit import record_event
from coverlane.application.drafts import Writer
from coverlane.application.jobs import ClaimedJob, enqueue_job


class Decision(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"


@dataclass(frozen=True)
class FinalEmail:
    """The exact email a person approved."""

    recipient: str
    subject: str
    body: str


class NotAwaitingApprovalError(Exception):
    """The run does not exist in this organization, or it is not waiting for a decision."""


class DraftNotFoundError(Exception):
    """The run has no such draft."""


def decide(
    connection: psycopg.Connection,
    organization_id: UUID,
    check_run_id: UUID,
    email_draft_id: UUID,
    *,
    decision: Decision,
    actor: str,
    final: FinalEmail | None = None,
) -> None:
    """Save a person's decision on one exact draft and queue the run, in one transaction.

    If the final email differs from the draft, it is saved as the next version and decided on.
    """
    # This also locks the run, so a second decision waits here and is then refused.
    run = connection.execute(
        """
        UPDATE app.check_runs SET status = 'queued'
        WHERE organization_id = %s AND id = %s AND status = 'awaiting_approval'
        """,
        [organization_id, check_run_id],
    )
    if run.rowcount == 0:
        raise NotAwaitingApprovalError

    if final:
        email_draft_id = _save_edit(
            connection, organization_id, check_run_id, email_draft_id, final, actor=actor
        )
    approval = connection.execute(
        """
        INSERT INTO app.approvals
          (organization_id, check_run_id, email_draft_id, decision, decided_by)
        SELECT organization_id, check_run_id, id, %s, %s FROM app.email_drafts
        WHERE organization_id = %s AND check_run_id = %s AND id = %s
        """,
        [decision, actor, organization_id, check_run_id, email_draft_id],
    )
    if approval.rowcount == 0:
        raise DraftNotFoundError

    enqueue_job(connection, organization_id, check_run_id)
    record_event(connection, organization_id, check_run_id, actor=actor, action=f"email_{decision}")


def _save_edit(
    connection: psycopg.Connection,
    organization_id: UUID,
    check_run_id: UUID,
    email_draft_id: UUID,
    final: FinalEmail,
    *,
    actor: str,
) -> UUID:
    """Return the version that holds the final email. Saves it if the person changed anything."""
    edit = connection.execute(
        """
        INSERT INTO app.email_drafts
          (organization_id, check_run_id, version, recipient, subject, body, written_by)
        SELECT organization_id, check_run_id, version + 1, %(recipient)s, %(subject)s, %(body)s,
               %(writer)s
        FROM app.email_drafts
        WHERE organization_id = %(organization_id)s AND check_run_id = %(check_run_id)s
          AND id = %(email_draft_id)s
          AND (recipient, subject, body) IS DISTINCT FROM (%(recipient)s, %(subject)s, %(body)s)
        RETURNING id
        """,
        {
            "recipient": final.recipient,
            "subject": final.subject,
            "body": final.body,
            "writer": Writer.PERSON,
            "organization_id": organization_id,
            "check_run_id": check_run_id,
            "email_draft_id": email_draft_id,
        },
    ).fetchone()
    if edit is None:
        return email_draft_id
    record_event(connection, organization_id, check_run_id, actor=actor, action="email_edited")
    return edit[0]


def needs_decision(connection: psycopg.Connection, job: ClaimedJob) -> bool:
    """Say whether a person has to decide on the run's email.

    Only a demo sends emails from here, to its test inbox. With an account, people use the draft in
    their own email app or not at all, which this app never learns (ADR 39).
    """
    organization = connection.execute(
        "SELECT FROM app.organizations WHERE id = %s AND ends_at IS NOT NULL",
        [job.organization_id],
    ).fetchone()
    return organization is not None


def find_decision(connection: psycopg.Connection, job: ClaimedJob) -> Decision | None:
    approval = connection.execute(
        "SELECT decision FROM app.approvals WHERE organization_id = %s AND check_run_id = %s",
        [job.organization_id, job.check_run_id],
    ).fetchone()
    return Decision(approval[0]) if approval else None
