from uuid import UUID

import psycopg


class AlreadyHasOrganizationError(Exception):
    """The user belongs to an organization, and nobody can belong to two."""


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


def organization_name(connection: psycopg.Connection, organization_id: UUID) -> str:
    # A membership's foreign key guarantees that its organization exists.
    [(name,)] = connection.execute(
        "SELECT name FROM app.organizations WHERE id = %s", [organization_id]
    ).fetchall()
    return name


def rename_organization(connection: psycopg.Connection, organization_id: UUID, name: str) -> None:
    connection.execute(
        "UPDATE app.organizations SET name = %s WHERE id = %s", [name, organization_id]
    )
