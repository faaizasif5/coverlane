from uuid import UUID

import psycopg

# The actor for actions the app takes without a person.
SYSTEM = "system"


def record_event(
    connection: psycopg.Connection,
    organization_id: UUID,
    check_run_id: UUID,
    *,
    actor: str,
    action: str,
) -> None:
    connection.execute(
        """
        INSERT INTO app.audit_events (organization_id, check_run_id, actor, action)
        VALUES (%s, %s, %s, %s)
        """,
        [organization_id, check_run_id, actor, action],
    )
