"""How many certificates a user can upload, because everyone shares one free LLM quota (ADR 19)."""

from uuid import UUID

import psycopg

UPLOADS_PER_DAY = 5


class UploadLimitError(Exception):
    """The user has uploaded as many certificates today as they can."""


def require_upload_left(
    connection: psycopg.Connection, organization_id: UUID, user_id: UUID
) -> None:
    """Refuse the user's next upload of this UTC day if it would be one too many.

    Later uploads of the same user wait here until the transaction ends, so two at once cannot both
    be the last one.
    """
    connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [str(user_id)])
    [(uploads,)] = connection.execute(
        """
        SELECT count(*) FROM app.audit_events AS event
        JOIN app.check_runs AS run
          ON run.organization_id = event.organization_id AND run.id = event.check_run_id
        JOIN app.certificates AS certificate
          ON certificate.organization_id = run.organization_id
          AND certificate.id = run.certificate_id
        WHERE event.organization_id = %s AND event.actor = %s AND event.action = 'check_started'
          AND event.created_at >= date_trunc('day', now(), 'UTC') AND certificate.sample IS NULL
        """,
        [organization_id, str(user_id)],
    ).fetchall()
    if uploads >= UPLOADS_PER_DAY:
        raise UploadLimitError
