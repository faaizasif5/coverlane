"""Creates organizations that have one row in every table."""

from dataclasses import dataclass
from typing import LiteralString
from uuid import UUID

import psycopg


@dataclass(frozen=True)
class Tenant:
    organization_id: UUID
    vendor_id: UUID
    certificate_id: UUID
    check_run_id: UUID


def create_tenant(admin: psycopg.Connection, name: str) -> Tenant:
    def insert(query: LiteralString, *values: object) -> UUID:
        row = admin.execute(query, values).fetchone()
        assert row is not None
        return row[0]

    organization_id = insert("INSERT INTO app.organizations (name) VALUES (%s) RETURNING id", name)
    vendor_id = insert(
        """
        INSERT INTO app.vendors (organization_id, name, contact_email)
        VALUES (%s, 'Example Roofing', 'office@example.com') RETURNING id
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
        INSERT INTO app.check_runs (organization_id, certificate_id, as_of)
        VALUES (%s, %s, '2027-01-15') RETURNING id
        """,
        organization_id,
        certificate_id,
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
    return Tenant(organization_id, vendor_id, certificate_id, check_run_id)
