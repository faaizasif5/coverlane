"""An approved email is queued once, sent with a key and marked as sent."""

from datetime import timedelta
from uuid import UUID

import psycopg
import pytest
from psycopg_pool import ConnectionPool
from runs import EXPIRED, add_decision, add_draft, add_job, add_run, events, outbox
from tenants import Tenant, create_tenant

from coverlane.application.email import (
    OutgoingEmail,
    mark_email_sent,
    queue_email,
    unsent_email,
)
from coverlane.application.jobs import ClaimedJob, LeaseLostError, claim_job
from coverlane.infrastructure.database import organization_transaction
from coverlane.infrastructure.fake_inbox import FakeInbox

EMAIL = OutgoingEmail("key-1", "office@example.com", "Subject", "Body")


def decided_job(
    admin: psycopg.Connection, pool: ConnectionPool, tenant: Tenant, decision: str
) -> ClaimedJob:
    run_id = add_run(admin, tenant, as_of=EXPIRED)
    add_decision(admin, tenant, run_id, add_draft(admin, tenant, run_id), decision)
    add_job(admin, tenant, run_id)
    with pool.connection() as connection:
        job = claim_job(connection, "worker", timedelta(minutes=1))
    assert job is not None
    return job


def test_an_approved_email_is_queued_and_marked_sent_once(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    job = decided_job(admin, worker_pool, tenant, "approved")

    for _ in range(2):
        with organization_transaction(worker_pool, job.organization_id) as connection:
            queue_email(connection, job)
    assert outbox(admin, job.check_run_id) == ["pending"]

    with organization_transaction(worker_pool, job.organization_id) as connection:
        email = unsent_email(connection, job)
    assert email is not None
    assert (email.recipient, email.subject, email.body) == ("office@example.com", "Subject", "Body")

    for _ in range(2):
        with organization_transaction(worker_pool, job.organization_id) as connection:
            mark_email_sent(connection, job, "message-1")
    with organization_transaction(worker_pool, job.organization_id) as connection:
        assert unsent_email(connection, job) is None
    assert outbox(admin, job.check_run_id) == ["sent"]
    assert events(admin, job.check_run_id) == ["email_sent"]


@pytest.mark.parametrize("approved", [0, 1])
def test_the_approved_draft_is_the_one_sent(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant, approved: int
) -> None:
    run_id = add_run(admin, tenant, as_of=EXPIRED)
    recipients = ["first@example.com", "second@example.com"]
    drafts = [
        add_draft(admin, tenant, run_id, version=version, recipient=recipient)
        for version, recipient in enumerate(recipients, start=1)
    ]
    add_decision(admin, tenant, run_id, drafts[approved], "approved")
    add_job(admin, tenant, run_id)
    with worker_pool.connection() as connection:
        job = claim_job(connection, "worker", timedelta(minutes=1))
    assert job is not None

    with organization_transaction(worker_pool, job.organization_id) as connection:
        queue_email(connection, job)
        email = unsent_email(connection, job)

    assert email is not None
    assert email.recipient == recipients[approved]


def test_a_rejected_email_is_never_queued(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    job = decided_job(admin, worker_pool, tenant, "rejected")

    with organization_transaction(worker_pool, job.organization_id) as connection:
        queue_email(connection, job)
        assert unsent_email(connection, job) is None

    assert outbox(admin, job.check_run_id) == []


def test_a_worker_that_lost_its_job_cannot_queue_read_or_mark(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    job = decided_job(admin, worker_pool, tenant, "approved")
    with organization_transaction(worker_pool, job.organization_id) as connection:
        queue_email(connection, job)
    admin.execute("UPDATE app.jobs SET lease_token = gen_random_uuid() WHERE id = %s", [job.id])

    def mark(connection: psycopg.Connection, job: ClaimedJob) -> None:
        mark_email_sent(connection, job, "message-1")

    for use_case in (queue_email, unsent_email, mark):
        with (
            pytest.raises(LeaseLostError),
            organization_transaction(worker_pool, job.organization_id) as connection,
        ):
            use_case(connection, job)

    assert outbox(admin, job.check_run_id) == ["pending"]


def test_the_inbox_returns_the_first_message_for_a_repeated_key(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    provider = FakeInbox(worker_pool, tenant.organization_id)

    first, repeated = provider.send(EMAIL), provider.send(EMAIL)

    assert repeated == first
    assert UUID(first)
    saved = admin.execute(
        "SELECT recipient, subject, body FROM app.inbox_messages WHERE idempotency_key = 'key-1'"
    ).fetchall()
    assert saved == [("office@example.com", "Subject", "Body")]


def test_organizations_can_use_the_same_key(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    other = create_tenant(admin, "Other")

    ours = FakeInbox(worker_pool, tenant.organization_id).send(EMAIL)
    theirs = FakeInbox(worker_pool, other.organization_id).send(EMAIL)

    assert ours != theirs
