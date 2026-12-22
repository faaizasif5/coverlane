from enum import StrEnum
from uuid import UUID

import psycopg

from coverlane.application.audit import record_event
from coverlane.application.jobs import ClaimedJob, enqueue_job


class Decision(StrEnum):
    APPROVED = "approved"
    REJECTED = "rejected"


class NotAwaitingApprovalError(Exception):
    """The run does not exist in this organization, or it is not waiting for a decision."""


class DraftNotFoundError(Exception):
    """The run has no such draft."""


def decide(
    connection: psycopg.Connection,
    organization_id: UUID,
    check_run_id: UUID,
    email_draft_id: UUID,
    *,
    decision: Decision,
    actor: str,
) -> None:
    """Save a person's decision on one exact draft and queue the run, in one transaction."""
    # This also locks the run, so a second decision waits here and is then refused.
    run = connection.execute(
        """
        UPDATE app.check_runs SET status = 'queued'
        WHERE organization_id = %s AND id = %s AND status = 'awaiting_approval'
        """,
        [organization_id, check_run_id],
    )
    if run.rowcount == 0:
        raise NotAwaitingApprovalError

    approval = connection.execute(
        """
        INSERT INTO app.approvals
          (organization_id, check_run_id, email_draft_id, decision, decided_by)
        SELECT organization_id, check_run_id, id, %s, %s FROM app.email_drafts
        WHERE organization_id = %s AND check_run_id = %s AND id = %s
        """,
        [decision, actor, organization_id, check_run_id, email_draft_id],
    )
    if approval.rowcount == 0:
        raise DraftNotFoundError

    enqueue_job(connection, organization_id, check_run_id)
    record_event(connection, organization_id, check_run_id, actor=actor, action=f"email_{decision}")


def find_decision(connection: psycopg.Connection, job: ClaimedJob) -> Decision | None:
    approval = connection.execute(
        "SELECT decision FROM app.approvals WHERE organization_id = %s AND check_run_id = %s",
        [job.organization_id, job.check_run_id],
    ).fetchone()
    return Decision(approval[0]) if approval else None
