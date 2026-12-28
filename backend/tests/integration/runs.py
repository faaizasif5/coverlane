"""Creates runs in a given state, and reads back what a run produced."""

from datetime import date
from typing import LiteralString
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb
from tenants import Tenant

from coverlane.application.audit import SYSTEM
from coverlane.domain.certificate import FieldName

# Every policy is in force on the first date. Only general liability has expired by the second.
IN_FORCE = date(2027, 1, 15)
EXPIRED = date(2027, 7, 15)


def add_run(
    admin: psycopg.Connection,
    tenant: Tenant,
    *,
    as_of: date,
    status: str = "queued",
    confirmed: bool = True,
) -> UUID:
    """Add a run. By default a person has already confirmed its fields."""
    row = admin.execute(
        """
        INSERT INTO app.check_runs
          (organization_id, certificate_id, requirement_set_id, as_of, status)
        VALUES (%s, %s, %s, %s, %s) RETURNING id
        """,
        [
            tenant.organization_id,
            tenant.certificate_id,
            tenant.requirement_set_id,
            as_of,
            status,
        ],
    ).fetchone()
    assert row is not None
    if confirmed:
        _add_confirmed_fields(admin, tenant, row[0])
    return row[0]


def _add_confirmed_fields(admin: psycopg.Connection, tenant: Tenant, run_id: UUID) -> None:
    names = admin.execute(
        """
        SELECT vendor.name, organization.name FROM app.vendors AS vendor
        JOIN app.organizations AS organization ON organization.id = vendor.organization_id
        WHERE vendor.id = %s
        """,
        [tenant.vendor_id],
    ).fetchone()
    assert names is not None
    # Meets the tenant's requirements exactly.
    values = dict.fromkeys(FieldName) | {
        FieldName.INSURED_NAME: names[0],
        FieldName.CERTIFICATE_HOLDER: names[1],
        FieldName.GENERAL_LIABILITY_EFFECTIVE_DATE: "2026-07-01",
        FieldName.GENERAL_LIABILITY_EXPIRY_DATE: "2027-06-30",
        FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT: "1000000",
        FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT: "2000000",
        FieldName.AUTO_LIABILITY_EFFECTIVE_DATE: "2026-09-15",
        FieldName.AUTO_LIABILITY_EXPIRY_DATE: "2027-09-14",
        FieldName.AUTO_LIABILITY_LIMIT: "1000000",
        FieldName.WORKERS_COMPENSATION_EFFECTIVE_DATE: "2026-08-01",
        FieldName.WORKERS_COMPENSATION_EXPIRY_DATE: "2027-07-31",
        FieldName.ADDITIONAL_INSURED: "yes",
    }
    admin.execute(
        """
        INSERT INTO app.extracted_fields (organization_id, check_run_id, name, status)
        SELECT %s, %s, unnest(%s::text[]), 'missing'
        """,
        [tenant.organization_id, run_id, list(FieldName)],
    )
    admin.execute(
        """
        INSERT INTO app.field_confirmations
          (organization_id, check_run_id, field_values, confirmed_by)
        VALUES (%s, %s, %s, 'Sam')
        """,
        [tenant.organization_id, run_id, Jsonb(values)],
    )


def add_decision(
    admin: psycopg.Connection, tenant: Tenant, run_id: UUID, draft_id: UUID, decision: str
) -> None:
    admin.execute(
        """
        INSERT INTO app.approvals
          (organization_id, check_run_id, email_draft_id, decision, decided_by)
        VALUES (%s, %s, %s, %s, 'Sam')
        """,
        [tenant.organization_id, run_id, draft_id, decision],
    )


def add_job(admin: psycopg.Connection, tenant: Tenant, run_id: UUID) -> None:
    admin.execute(
        "INSERT INTO app.jobs (organization_id, check_run_id) VALUES (%s, %s)",
        [tenant.organization_id, run_id],
    )


def add_draft(
    admin: psycopg.Connection,
    tenant: Tenant,
    run_id: UUID,
    *,
    version: int = 1,
    recipient: str = "office@example.com",
) -> UUID:
    row = admin.execute(
        """
        INSERT INTO app.email_drafts
          (organization_id, check_run_id, version, recipient, subject, body, written_by)
        VALUES (%s, %s, %s, %s, 'Subject', 'Body', 'llm') RETURNING id
        """,
        [tenant.organization_id, run_id, version, recipient],
    ).fetchone()
    assert row is not None
    return row[0]


def read(admin: psycopg.Connection, query: LiteralString, run_id: UUID) -> list[object]:
    """Return the first column of a query about one run."""
    return [value for (value, *_) in admin.execute(query, [run_id]).fetchall()]


def run_status(admin: psycopg.Connection, run_id: UUID) -> object:
    return read(admin, "SELECT status FROM app.check_runs WHERE id = %s", run_id)[0]


def job_statuses(admin: psycopg.Connection, run_id: UUID) -> list[object]:
    return read(
        admin, "SELECT status FROM app.jobs WHERE check_run_id = %s ORDER BY created_at", run_id
    )


def outcomes(admin: psycopg.Connection, run_id: UUID) -> list[object]:
    return read(
        admin, "SELECT outcome FROM app.findings WHERE check_run_id = %s ORDER BY outcome", run_id
    )


def drafts(admin: psycopg.Connection, run_id: UUID) -> list[object]:
    return read(admin, "SELECT id FROM app.email_drafts WHERE check_run_id = %s", run_id)


def outbox(admin: psycopg.Connection, run_id: UUID) -> list[object]:
    return read(
        admin,
        """
        SELECT outbox.status FROM app.outbox_emails AS outbox
        JOIN app.approvals AS approval ON approval.id = outbox.approval_id
        WHERE approval.check_run_id = %s
        """,
        run_id,
    )


def inbox(admin: psycopg.Connection, run_id: UUID) -> list[object]:
    """Return the recipients of the messages the fake provider accepted for this run.

    Counts every message in the organization except those of other runs, so a second message sent
    with a different key is not missed.
    """
    return read(
        admin,
        """
        SELECT message.recipient FROM app.inbox_messages AS message
        JOIN app.check_runs AS run ON run.organization_id = message.organization_id
        WHERE run.id = %s AND NOT EXISTS (
          SELECT FROM app.approvals AS other
          WHERE other.check_run_id <> run.id
            AND message.idempotency_key = 'approval-' || other.id
        )
        """,
        run_id,
    )


def decisions(admin: psycopg.Connection, run_id: UUID) -> list[object]:
    return read(admin, "SELECT decision FROM app.approvals WHERE check_run_id = %s", run_id)


def events(admin: psycopg.Connection, run_id: UUID) -> list[object]:
    return read(
        admin,
        "SELECT action FROM app.audit_events WHERE check_run_id = %s ORDER BY created_at",
        run_id,
    )


def add_event(
    admin: psycopg.Connection, tenant: Tenant, run_id: UUID, action: str, actor: str = SYSTEM
) -> None:
    admin.execute(
        """
        INSERT INTO app.audit_events (organization_id, check_run_id, actor, action)
        VALUES (%s, %s, %s, %s)
        """,
        [tenant.organization_id, run_id, actor, action],
    )
