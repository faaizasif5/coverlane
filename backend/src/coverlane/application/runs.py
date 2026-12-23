"""What a run has done so far. See docs/adr/0017-stream-the-steps-of-a-run.md."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import psycopg
from psycopg.rows import class_row

from coverlane.application.checks import Check, get_check
from coverlane.application.vendors import Vendor, get_vendor


@dataclass(frozen=True)
class Step:
    action: str
    # A user's ID, or "system".
    actor: str
    at: datetime


@dataclass(frozen=True)
class Run:
    check: Check
    vendor: Vendor
    # Oldest first.
    steps: list[Step]
    # How many fields a person changed while confirming.
    corrected_fields: int
    # None until the rules have run.
    has_issues: bool | None
    # How many messages of this run the email provider accepted.
    inbox_messages: int


def get_run(connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID) -> Run:
    """Needs a snapshot, or the status and the steps can be from different moments."""
    check = get_check(connection, organization_id, check_run_id)
    return Run(
        check=check,
        vendor=get_vendor(connection, organization_id, check.vendor_id),
        steps=_steps(connection, organization_id, check_run_id),
        corrected_fields=_corrected_fields(connection, organization_id, check_run_id),
        has_issues=_has_issues(connection, organization_id, check_run_id),
        inbox_messages=_inbox_messages(connection, organization_id, check_run_id),
    )


def _steps(connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID) -> list[Step]:
    with connection.cursor(row_factory=class_row(Step)) as cursor:
        return cursor.execute(
            """
            SELECT action, actor, created_at AS at FROM app.audit_events
            WHERE organization_id = %s AND check_run_id = %s
            ORDER BY created_at, id
            """,
            [organization_id, check_run_id],
        ).fetchall()


def _corrected_fields(
    connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID
) -> int:
    row = connection.execute(
        """
        SELECT count(*) FROM app.extracted_fields AS field
        JOIN app.field_confirmations AS confirmation
          ON confirmation.organization_id = field.organization_id
          AND confirmation.check_run_id = field.check_run_id
        WHERE field.organization_id = %s AND field.check_run_id = %s
          AND confirmation.field_values ->> field.name IS DISTINCT FROM field.value
        """,
        [organization_id, check_run_id],
    ).fetchone()
    assert row is not None  # noqa: S101 - count always returns a row
    return row[0]


def _has_issues(
    connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID
) -> bool | None:
    row = connection.execute(
        """
        SELECT bool_or(outcome = 'issue') FROM app.findings
        WHERE organization_id = %s AND check_run_id = %s
        """,
        [organization_id, check_run_id],
    ).fetchone()
    assert row is not None  # noqa: S101 - an aggregate always returns a row
    return row[0]


def _inbox_messages(
    connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID
) -> int:
    [(count,)] = connection.execute(
        """
        SELECT count(*) FROM app.inbox_messages AS message
        JOIN app.outbox_emails AS outbox
          ON outbox.organization_id = message.organization_id
          AND outbox.idempotency_key = message.idempotency_key
        JOIN app.approvals AS approval
          ON approval.organization_id = outbox.organization_id
          AND approval.id = outbox.approval_id
        WHERE message.organization_id = %s AND approval.check_run_id = %s
        """,
        [organization_id, check_run_id],
    ).fetchall()
    return count
