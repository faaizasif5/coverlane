from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import psycopg
from psycopg.rows import class_row


class AlreadyHasOrganizationError(Exception):
    """The user belongs to an organization, and nobody can belong to two."""


class NoWorkspaceError(Exception):
    """The user has no organization that they could delete. A demo ends by itself."""


def create_organization(connection: psycopg.Connection, name: str) -> None:
    """Create an organization, with sample requirements, for the transaction's user."""
    try:
        connection.execute("SELECT app.create_workspace(%s)", [name])
    except psycopg.errors.UniqueViolation:
        raise AlreadyHasOrganizationError from None


def find_organization(connection: psycopg.Connection, user_id: UUID) -> UUID | None:
    """Return the user's organization, or None if they have none."""
    row = connection.execute(
        "SELECT organization_id FROM app.organization_members WHERE user_id = %s", [user_id]
    ).fetchone()
    return row[0] if row else None


@dataclass(frozen=True)
class Organization:
    name: str
    # Only a demo ends (ADR 19).
    ends_at: datetime | None


def get_organization(connection: psycopg.Connection, organization_id: UUID) -> Organization:
    with connection.cursor(row_factory=class_row(Organization)) as cursor:
        # A membership's foreign key guarantees that its organization exists.
        [organization] = cursor.execute(
            "SELECT name, ends_at FROM app.organizations WHERE id = %s", [organization_id]
        ).fetchall()
    return organization


def has_ended(connection: psycopg.Connection, organization_id: UUID) -> bool:
    row = connection.execute(
        "SELECT FROM app.organizations WHERE id = %s AND ends_at <= now()", [organization_id]
    ).fetchone()
    return row is not None


def rename_organization(connection: psycopg.Connection, organization_id: UUID, name: str) -> None:
    connection.execute(
        "UPDATE app.organizations SET name = %s WHERE id = %s", [name, organization_id]
    )
