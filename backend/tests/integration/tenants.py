"""Creates organizations that have one row in every table."""

from dataclasses import dataclass
from typing import LiteralString
from uuid import UUID

import psycopg


@dataclass(frozen=True)
class Tenant:
    organization_id: UUID
    vendor_id: UUID
    user_id: UUID
    requirement_set_id: UUID
    certificate_id: UUID
    check_run_id: UUID


def make_demo(admin: psycopg.Connection, tenant: Tenant) -> None:
    """Only a demo's checks wait for a decision on the email (ADR 39)."""
    admin.execute(
        "UPDATE app.organizations SET ends_at = now() + interval '1 day' WHERE id = %s",
        [tenant.organization_id],
    )


def create_tenant(admin: psycopg.Connection, name: str) -> Tenant:
    def insert(query: LiteralString, *values: object) -> UUID:
        row = admin.execute(query, values).fetchone()
        assert row is not None
        return row[0]

    organization_id = insert("INSERT INTO app.organizations (name) VALUES (%s) RETURNING id", name)
    user_id = insert(
        """
        INSERT INTO app.organization_members (user_id, organization_id)
        VALUES (gen_random_uuid(), %s) RETURNING user_id
        """,
        organization_id,
    )
    vendor_id = insert(
        """
        INSERT INTO app.vendors (organization_id, name, contact_email)
        VALUES (%s, 'Northwind Example Roofing LLC', 'office@example.com') RETURNING id
        """,
        organization_id,
    )
    requirement_set_id = insert(
        """
        INSERT INTO app.requirement_sets
          (organization_id, version, general_liability_each_occurrence, general_liability_aggregate,
           auto_liability, additional_insured)
        VALUES (%s, 1, 1000000, 2000000, 1000000, true) RETURNING id
        """,
        organization_id,
    )
    certificate_id = insert(
        """
        INSERT INTO app.certificates (organization_id, vendor_id, storage_path, sha256)
        VALUES (%s, %s, 'samples/one.pdf', repeat('a', 64)) RETURNING id
        """,
        organization_id,
        vendor_id,
    )
    check_run_id = insert(
        """
        INSERT INTO app.check_runs (organization_id, certificate_id, requirement_set_id, as_of)
        VALUES (%s, %s, %s, '2027-01-15') RETURNING id
        """,
        organization_id,
        certificate_id,
        requirement_set_id,
    )
    insert(
        """
        INSERT INTO app.extracted_fields
          (organization_id, check_run_id, name, status, value, quote, page,
           box_left, box_top, box_right, box_bottom)
        VALUES (%s, %s, 'insured_name', 'found', 'Example', 'Example', 1, 0, 0, 1, 1) RETURNING id
        """,
        organization_id,
        check_run_id,
    )
    insert(
        """
        INSERT INTO app.field_confirmations
          (organization_id, check_run_id, field_values, confirmed_by)
        VALUES (%s, %s, '{"insured_name": "Example"}', 'test') RETURNING id
        """,
        organization_id,
        check_run_id,
    )
    insert(
        """
        INSERT INTO app.findings (organization_id, check_run_id, rule, outcome, reason, fields)
        VALUES (%s, %s, 'insured_name', 'issue', 'Example reason', '{insured_name}') RETURNING id
        """,
        organization_id,
        check_run_id,
    )
    email_draft_id = insert(
        """
        INSERT INTO app.email_drafts
          (organization_id, check_run_id, version, recipient, subject, body, written_by)
        VALUES (%s, %s, 1, 'office@example.com', 'Example subject', 'Example body', 'llm')
        RETURNING id
        """,
        organization_id,
        check_run_id,
    )
    approval_id = insert(
        """
        INSERT INTO app.approvals
          (organization_id, check_run_id, email_draft_id, decision, decided_by)
        VALUES (%s, %s, %s, 'approved', 'test') RETURNING id
        """,
        organization_id,
        check_run_id,
        email_draft_id,
    )
    insert(
        """
        INSERT INTO app.outbox_emails (organization_id, approval_id, idempotency_key)
        VALUES (%s, %s, %s) RETURNING id
        """,
        organization_id,
        approval_id,
        f"approval-{approval_id}",
    )
    insert(
        """
        INSERT INTO app.inbox_messages
          (organization_id, idempotency_key, recipient, subject, body)
        VALUES (%s, %s, 'office@example.com', 'Example subject', 'Example body') RETURNING id
        """,
        organization_id,
        f"approval-{approval_id}",
    )
    insert(
        """
        INSERT INTO app.audit_events (organization_id, check_run_id, actor, action)
        VALUES (%s, %s, 'test', 'created') RETURNING id
        """,
        organization_id,
        check_run_id,
    )
    insert(
        """
        INSERT INTO app.jobs (organization_id, check_run_id, status)
        VALUES (%s, %s, 'completed') RETURNING id
        """,
        organization_id,
        check_run_id,
    )
    insert(
        """
        INSERT INTO app.deleted_checks (organization_id, actor, was_sample, started_at)
        VALUES (%s, 'test', false, now()) RETURNING id
        """,
        organization_id,
    )
    return Tenant(
        organization_id, vendor_id, user_id, requirement_set_id, certificate_id, check_run_id
    )
