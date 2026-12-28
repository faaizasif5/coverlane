"""How many checks a user can start in a day (ADR 19)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import psycopg

# These do not use the LLM, but everyone shares one worker and one small database.
SAMPLES_PER_DAY = 20


class UploadLimitError(Exception):
    """The user has uploaded as many certificates today as they can."""


class SampleLimitError(Exception):
    """The user has checked as many samples today as they can."""


@dataclass(frozen=True)
class Uploads:
    """What a user can still upload in this UTC day."""

    limit: int
    left: int
    # When the next day begins.
    again_at: datetime


def find_uploads(
    connection: psycopg.Connection, organization_id: UUID, user_id: UUID, limit: int
) -> Uploads:
    """Only for showing it. An upload at the same moment can still change it."""
    started = _started_today(connection, organization_id, user_id, samples=False)
    [(again_at,)] = connection.execute(
        "SELECT date_trunc('day', now(), 'UTC') + interval '24 hours'"
    ).fetchall()
    # The setting can have become smaller during the day.
    return Uploads(limit, max(limit - started, 0), again_at)


def require_upload_left(
    connection: psycopg.Connection, organization_id: UUID, user_id: UUID, limit: int
) -> None:
    """Refuse the user's next upload of this UTC day if it would be one too many."""
    _lock(connection, user_id)
    if _started_today(connection, organization_id, user_id, samples=False) >= limit:
        raise UploadLimitError


def require_sample_left(
    connection: psycopg.Connection, organization_id: UUID, user_id: UUID
) -> None:
    """Refuse the user's next sample of this UTC day if it would be one too many."""
    _lock(connection, user_id)
    if _started_today(connection, organization_id, user_id, samples=True) >= SAMPLES_PER_DAY:
        raise SampleLimitError


def _lock(connection: psycopg.Connection, user_id: UUID) -> None:
    """Let the same user's next check wait here until the transaction ends.

    Otherwise two checks at once could both be the last one.
    """
    connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [str(user_id)])


def _started_today(
    connection: psycopg.Connection, organization_id: UUID, user_id: UUID, *, samples: bool
) -> int:
    """Count the user's checks of one kind."""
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
