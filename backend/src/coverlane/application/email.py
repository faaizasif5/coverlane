"""Sends an approved email exactly once. See docs/adr/0005-email-outbox.md."""

from dataclasses import dataclass
from typing import Protocol

import psycopg
from psycopg.rows import class_row

from coverlane.application.audit import SYSTEM, record_event
from coverlane.application.jobs import ClaimedJob, require_lease


@dataclass(frozen=True)
class OutgoingEmail:
    idempotency_key: str
    recipient: str
    subject: str
    body: str


class EmailSender(Protocol):
    def send(self, email: OutgoingEmail) -> str:
        """Send the email and return the provider's message ID.

        A repeated idempotency key must return the first message's ID and send nothing, because
        after a crash we cannot tell whether the email was already sent.
        """
        ...


def queue_email(connection: psycopg.Connection, job: ClaimedJob) -> None:
    """Queue the run's approved email. Does nothing if it was rejected. Safe to repeat."""
    require_lease(connection, job)
    connection.execute(
        """
        INSERT INTO app.outbox_emails (organization_id, approval_id, idempotency_key)
        SELECT organization_id, id, 'approval-' || id FROM app.approvals
        WHERE organization_id = %s AND check_run_id = %s AND decision = 'approved'
        ON CONFLICT (organization_id, approval_id) DO NOTHING
        """,
        [job.organization_id, job.check_run_id],
    )


def unsent_email(connection: psycopg.Connection, job: ClaimedJob) -> OutgoingEmail | None:
    """Return the run's queued email, with the exact text and address that were approved."""
    require_lease(connection, job)
    with connection.cursor(row_factory=class_row(OutgoingEmail)) as cursor:
        return cursor.execute(
            """
            SELECT outbox.idempotency_key, draft.recipient, draft.subject, draft.body
            FROM app.outbox_emails AS outbox
            JOIN app.approvals AS approval
              ON approval.organization_id = outbox.organization_id
              AND approval.id = outbox.approval_id
            JOIN app.email_drafts AS draft
              ON draft.organization_id = approval.organization_id
              AND draft.id = approval.email_draft_id
            WHERE outbox.organization_id = %s AND approval.check_run_id = %s
              AND outbox.status = 'pending'
            """,
            [job.organization_id, job.check_run_id],
        ).fetchone()


def mark_email_sent(
    connection: psycopg.Connection, job: ClaimedJob, provider_message_id: str
) -> None:
    """Record that the provider accepted the run's email. Safe to repeat."""
    require_lease(connection, job)
    outbox = connection.execute(
        """
        UPDATE app.outbox_emails AS outbox
        SET status = 'sent', provider_message_id = %s, sent_at = now()
        FROM app.approvals AS approval
        WHERE outbox.organization_id = %s AND outbox.status = 'pending'
          AND approval.organization_id = outbox.organization_id
          AND approval.id = outbox.approval_id AND approval.check_run_id = %s
        """,
        [provider_message_id, job.organization_id, job.check_run_id],
    )
    if outbox.rowcount > 0:
        record_event(
            connection, job.organization_id, job.check_run_id, actor=SYSTEM, action="email_sent"
        )
