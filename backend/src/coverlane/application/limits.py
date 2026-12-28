"""How many checks a user can start in a day (ADR 19)."""

from uuid import UUID

import psycopg

# Everyone shares one free LLM quota.
UPLOADS_PER_DAY = 5
# These do not use the LLM, but everyone shares one worker and one small database.
SAMPLES_PER_DAY = 20


class UploadLimitError(Exception):
    """The user has uploaded as many certificates today as they can."""


class SampleLimitError(Exception):
    """The user has checked as many samples today as they can."""


def require_upload_left(
    connection: psycopg.Connection, organization_id: UUID, user_id: UUID
) -> None:
    """Refuse the user's next upload of this UTC day if it would be one too many."""
    if _started_today(connection, organization_id, user_id, samples=False) >= UPLOADS_PER_DAY:
        raise UploadLimitError


def require_sample_left(
    connection: psycopg.Connection, organization_id: UUID, user_id: UUID
) -> None:
    """Refuse the user's next sample of this UTC day if it would be one too many."""
    if _started_today(connection, organization_id, user_id, samples=True) >= SAMPLES_PER_DAY:
        raise SampleLimitError


def _started_today(
    connection: psycopg.Connection, organization_id: UUID, user_id: UUID, *, samples: bool
) -> int:
    """Count the user's checks of one kind.

    Another count for the same user waits here until the transaction ends, so two checks at once
    cannot both be the last one.
    """
    connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [str(user_id)])
    [(started,)] = connection.execute(
        """
        SELECT (
          SELECT count(*) FROM app.audit_events AS event
          JOIN app.check_runs AS run
            ON run.organization_id = event.organization_id AND run.id = event.check_run_id
          JOIN app.certificates AS certificate
            ON certificate.organization_id = run.organization_id
            AND certificate.id = run.certificate_id
          WHERE event.organization_id = %(organization)s AND event.actor = %(user)s
            AND event.action = 'check_started'
            AND event.created_at >= date_trunc('day', now(), 'UTC')
            AND (certificate.sample IS NOT NULL) = %(samples)s
        ) + (
          -- Deleting a vendor gives nothing back.
          SELECT count(*) FROM app.deleted_checks
          WHERE organization_id = %(organization)s AND actor = %(user)s
            AND started_at >= date_trunc('day', now(), 'UTC') AND was_sample = %(samples)s
        )
        """,
        {"organization": organization_id, "user": str(user_id), "samples": samples},
    ).fetchall()
    return started
