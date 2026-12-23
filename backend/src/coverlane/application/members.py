from uuid import UUID

import psycopg


def find_organization(connection: psycopg.Connection, user_id: UUID) -> UUID | None:
    """Return the user's organization, or None if they have none."""
    row = connection.execute(
        "SELECT organization_id FROM app.organization_members WHERE user_id = %s", [user_id]
    ).fetchone()
    return row[0] if row else None
