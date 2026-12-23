from collections.abc import Callable
from datetime import date, timedelta
from uuid import UUID

import psycopg
import pytest
from psycopg_pool import ConnectionPool
from runs import EXPIRED, IN_FORCE, add_job, add_run, drafts, events, outcomes, read
from tenants import Tenant

from coverlane.application.drafts import draft_email
from coverlane.application.evaluation import evaluate_certificate
from coverlane.application.jobs import ClaimedJob, LeaseLostError, claim_job
from coverlane.infrastructure.database import organization_transaction


def add_queued_run(admin: psycopg.Connection, tenant: Tenant, as_of: date) -> UUID:
    run_id = add_run(admin, tenant, as_of=as_of)
    add_job(admin, tenant, run_id)
    return run_id


def claim(pool: ConnectionPool) -> ClaimedJob:
    with pool.connection() as connection:
        job = claim_job(connection, "worker", timedelta(minutes=1))
    assert job is not None
    return job


@pytest.mark.parametrize(
    ("as_of", "has_issues", "outcome"), [(IN_FORCE, False, "pass"), (EXPIRED, True, "issue")]
)
def test_evaluating_twice_saves_each_finding_once(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    tenant: Tenant,
    as_of: date,
    has_issues: bool,
    outcome: str,
) -> None:
    run_id = add_queued_run(admin, tenant, as_of)
    job = claim(worker_pool)

    for _ in range(2):
        with organization_transaction(worker_pool, job.organization_id) as connection:
            assert evaluate_certificate(connection, job) is has_issues

    assert outcomes(admin, run_id) == [outcome]
    assert events(admin, run_id) == ["certificate_evaluated"]


def test_repeating_an_evaluation_returns_the_saved_result(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    """A new release can change a rule between two attempts at the same run."""
    run_id = add_queued_run(admin, tenant, IN_FORCE)
    admin.execute(
        """
        INSERT INTO app.findings (organization_id, check_run_id, rule, outcome, reason, fields)
        VALUES (%s, %s, 'general_liability_in_force', 'issue', 'Saved by the old release',
                '{general_liability_expiry_date}')
        """,
        [tenant.organization_id, run_id],
    )
    job = claim(worker_pool)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        assert evaluate_certificate(connection, job) is True


def test_drafting_twice_saves_one_draft_that_lists_the_issues(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    run_id = add_queued_run(admin, tenant, EXPIRED)
    job = claim(worker_pool)
    with organization_transaction(worker_pool, job.organization_id) as connection:
        evaluate_certificate(connection, job)

    for _ in range(2):
        with organization_transaction(worker_pool, job.organization_id) as connection:
            draft_email(connection, job)

    assert len(drafts(admin, run_id)) == 1
    (body,) = read(admin, "SELECT body FROM app.email_drafts WHERE check_run_id = %s", run_id)
    assert "- General liability expired on 2027-06-30." in str(body)
    assert read(
        admin, "SELECT recipient FROM app.email_drafts WHERE check_run_id = %s", run_id
    ) == ["office@example.com"]
    assert events(admin, run_id) == ["certificate_evaluated", "email_drafted"]


@pytest.mark.parametrize("step", [evaluate_certificate, draft_email])
def test_a_worker_that_lost_its_job_saves_nothing(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    tenant: Tenant,
    step: Callable[[psycopg.Connection, ClaimedJob], object],
) -> None:
    run_id = add_queued_run(admin, tenant, EXPIRED)
    job = claim(worker_pool)
    admin.execute("UPDATE app.jobs SET lease_token = gen_random_uuid() WHERE id = %s", [job.id])

    with (
        pytest.raises(LeaseLostError),
        organization_transaction(worker_pool, job.organization_id) as connection,
    ):
        step(connection, job)

    assert outcomes(admin, run_id) == drafts(admin, run_id) == events(admin, run_id) == []
