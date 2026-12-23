from dataclasses import dataclass
from uuid import UUID, uuid4

import psycopg
from psycopg.rows import class_row


class VendorNotFoundError(Exception):
    """The vendor does not exist in this organization."""


@dataclass(frozen=True)
class Vendor:
    id: UUID
    name: str
    contact_email: str


def add_vendor(
    connection: psycopg.Connection, organization_id: UUID, *, name: str, contact_email: str
) -> Vendor:
    vendor = Vendor(uuid4(), name, contact_email)
    connection.execute(
        """
        INSERT INTO app.vendors (id, organization_id, name, contact_email)
        VALUES (%s, %s, %s, %s)
        """,
        [vendor.id, organization_id, name, contact_email],
    )
    return vendor


def update_vendor(connection: psycopg.Connection, organization_id: UUID, vendor: Vendor) -> None:
    updated = connection.execute(
        """
        UPDATE app.vendors SET name = %s, contact_email = %s
        WHERE organization_id = %s AND id = %s
        """,
        [vendor.name, vendor.contact_email, organization_id, vendor.id],
    )
    if updated.rowcount == 0:
        raise VendorNotFoundError


def get_vendor(connection: psycopg.Connection, organization_id: UUID, vendor_id: UUID) -> Vendor:
    with connection.cursor(row_factory=class_row(Vendor)) as cursor:
        vendor = cursor.execute(
            """
            SELECT id, name, contact_email FROM app.vendors
            WHERE organization_id = %s AND id = %s
            """,
            [organization_id, vendor_id],
        ).fetchone()
    if vendor is None:
        raise VendorNotFoundError
    return vendor


def list_vendors(connection: psycopg.Connection, organization_id: UUID) -> list[Vendor]:
    with connection.cursor(row_factory=class_row(Vendor)) as cursor:
        return cursor.execute(
            """
            SELECT id, name, contact_email FROM app.vendors
            WHERE organization_id = %s ORDER BY lower(name), id
            """,
            [organization_id],
        ).fetchall()
