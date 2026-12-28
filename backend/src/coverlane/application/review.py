"""Everything a person needs to review one check."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import psycopg
from psycopg.rows import class_row, dict_row

from coverlane.application.checks import Check, get_check
from coverlane.application.fields import READ_WITHOUT_PICTURE, remarks_from_json
from coverlane.application.vendors import Vendor, get_vendor
from coverlane.domain.certificate import Evidence, FieldName, FieldStatus, Remarks
from coverlane.domain.document import Box
from coverlane.domain.rules import Outcome, Rule


@dataclass(frozen=True)
class ReviewedField:
    """Values are texts, written by value_to_text."""

    name: FieldName
    # What the LLM reported and our code checked.
    status: FieldStatus
    value: str | None
    evidence: Evidence | None
    # None if nobody has confirmed it yet, or if it is not on the certificate.
    confirmed_value: str | None


@dataclass(frozen=True)
class SavedFinding:
    rule: Rule
    outcome: Outcome
    reason: str
    fields: list[FieldName]


@dataclass(frozen=True)
class ReviewedEmail:
    """The newest version, which is the one that was decided on."""

    id: UUID
    recipient: str
    subject: str
    body: str
    written_by: str
    decision: str | None
    decided_at: datetime | None
    sent_at: datetime | None


@dataclass(frozen=True)
class Review:
    check: Check
    vendor: Vendor
    # In the order of FieldName. Empty until the certificate has been read.
    fields: list[ReviewedField]
    remarks: Remarks | None
    # Its picture would have helped, but could not be used (ADR 27).
    read_without_picture: bool
    confirmed_at: datetime | None
    # In the order of the rules.
    findings: list[SavedFinding]
    email: ReviewedEmail | None


def get_review(connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID) -> Review:
    # First, so what the status promises was already saved when the rest is read.
    check = get_check(connection, organization_id, check_run_id)
    confirmed_at, confirmed = _confirmation(connection, organization_id, check_run_id)
    return Review(
        check=check,
        vendor=get_vendor(connection, organization_id, check.vendor_id),
        fields=_fields(connection, organization_id, check_run_id, confirmed),
        remarks=_remarks(connection, organization_id, check_run_id),
        read_without_picture=_read_without_picture(connection, organization_id, check_run_id),
        confirmed_at=confirmed_at,
        findings=_findings(connection, organization_id, check_run_id),
        email=_email(connection, organization_id, check_run_id),
    )


def _confirmation(
    connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID
) -> tuple[datetime | None, dict[str, str | None]]:
    row = connection.execute(
        """
        SELECT created_at, field_values FROM app.field_confirmations
        WHERE organization_id = %s AND check_run_id = %s
        """,
        [organization_id, check_run_id],
    ).fetchone()
    return (row[0], row[1]) if row else (None, {})


def _fields(
    connection: psycopg.Connection,
    organization_id: UUID,
    check_run_id: UUID,
    confirmed: dict[str, str | None],
) -> list[ReviewedField]:
    with connection.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            """
            SELECT name, status, value, quote, page, box_left, box_top, box_right, box_bottom
            FROM app.extracted_fields
            WHERE organization_id = %s AND check_run_id = %s
            ORDER BY array_position(%s::text[], name)
            """,
            [organization_id, check_run_id, list(FieldName)],
        ).fetchall()
    return [
        ReviewedField(
            name=FieldName(row["name"]),
            status=FieldStatus(row["status"]),
            value=row["value"],
            evidence=(
                None
                if row["page"] is None
                else Evidence(
                    row["page"],
                    Box(row["box_left"], row["box_top"], row["box_right"], row["box_bottom"]),
                    row["quote"],
                )
            ),
            confirmed_value=confirmed.get(row["name"]),
        )
        for row in rows
    ]


def _remarks(
    connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID
) -> Remarks | None:
    row = connection.execute(
        "SELECT remarks FROM app.check_runs WHERE organization_id = %s AND id = %s",
        [organization_id, check_run_id],
    ).fetchone()
    return remarks_from_json(row[0]) if row else None


def _read_without_picture(
    connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID
) -> bool:
    [(found,)] = connection.execute(
        """
        SELECT EXISTS (
          SELECT FROM app.audit_events
          WHERE organization_id = %s AND check_run_id = %s AND action = %s
        )
        """,
        [organization_id, check_run_id, READ_WITHOUT_PICTURE],
    ).fetchall()
    return found


def _findings(
    connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID
) -> list[SavedFinding]:
    with connection.cursor(row_factory=class_row(SavedFinding)) as cursor:
        return cursor.execute(
            """
            SELECT rule, outcome, reason, fields FROM app.findings
            WHERE organization_id = %s AND check_run_id = %s
            ORDER BY array_position(%s::text[], rule)
            """,
            [organization_id, check_run_id, list(Rule)],
        ).fetchall()


def _email(
    connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID
) -> ReviewedEmail | None:
    with connection.cursor(row_factory=class_row(ReviewedEmail)) as cursor:
        return cursor.execute(
            """
            SELECT draft.id, draft.recipient, draft.subject, draft.body, draft.written_by,
                   approval.decision, approval.created_at AS decided_at, outbox.sent_at
            FROM app.email_drafts AS draft
            LEFT JOIN app.approvals AS approval
              ON approval.organization_id = draft.organization_id
              AND approval.email_draft_id = draft.id
            LEFT JOIN app.outbox_emails AS outbox
              ON outbox.organization_id = approval.organization_id
              AND outbox.approval_id = approval.id
            WHERE draft.organization_id = %s AND draft.check_run_id = %s
            ORDER BY draft.version DESC LIMIT 1
            """,
            [organization_id, check_run_id],
        ).fetchone()
