from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import UUID, uuid4

import psycopg
import pytest
from psycopg_pool import ConnectionPool
from runs import EXPIRED, add_draft, add_run, decisions, events, job_statuses, run_status
from tenants import Tenant, create_tenant

from coverlane.application.approvals import (
    Decision,
    DraftNotFoundError,
    NotAwaitingApprovalError,
    decide,
)
from coverlane.infrastructure.database import create_pool, organization_transaction


@pytest.fixture
def api_pool(api_url: str) -> Iterator[ConnectionPool]:
    with create_pool(api_url, max_size=2) as pool:
        yield pool


@pytest.fixture
def paused(admin: psycopg.Connection, tenant: Tenant) -> tuple[UUID, UUID]:
    """A run that is waiting for a decision, and its draft."""
    run_id = add_run(admin, tenant, as_of=EXPIRED, status="awaiting_approval")
    return run_id, add_draft(admin, tenant, run_id)


@pytest.mark.parametrize("decision", list(Decision))
def test_a_decision_is_saved_and_the_run_is_queued(
    admin: psycopg.Connection,
    api_pool: ConnectionPool,
    tenant: Tenant,
    paused: tuple[UUID, UUID],
    decision: Decision,
) -> None:
    run_id, draft_id = paused

    with organization_transaction(api_pool, tenant.organization_id) as connection:
        decide(connection, tenant.organization_id, run_id, draft_id, decision=decision, actor="Sam")

    saved = admin.execute(
        "SELECT decision, email_draft_id, decided_by FROM app.approvals WHERE check_run_id = %s",
        [run_id],
    ).fetchall()
    assert saved == [(decision.value, draft_id, "Sam")]
    assert run_status(admin, run_id) == "queued"
    assert job_statuses(admin, run_id) == ["queued"]
    assert events(admin, run_id) == [f"email_{decision.value}"]


def test_only_one_of_two_people_deciding_at_once_succeeds(
    admin: psycopg.Connection,
    api_pool: ConnectionPool,
    tenant: Tenant,
    paused: tuple[UUID, UUID],
) -> None:
    run_id, draft_id = paused
    both_ready = Barrier(2)

    def attempt(decision: Decision) -> str:
        both_ready.wait(timeout=5)
        try:
            with organization_transaction(api_pool, tenant.organization_id) as connection:
                decide(
                    connection,
                    tenant.organization_id,
                    run_id,
                    draft_id,
                    decision=decision,
                    actor="Sam",
                )
        except NotAwaitingApprovalError:
            return "refused"
        return decision.value

    with ThreadPoolExecutor(2) as people:
        results = list(people.map(attempt, Decision))

    assert results.count("refused") == 1
    assert decisions(admin, run_id) == [result for result in results if result != "refused"]
    assert job_statuses(admin, run_id) == ["queued"]


@pytest.mark.parametrize("status", ["queued", "completed", "failed"])
def test_a_run_that_is_not_waiting_cannot_be_decided(
    admin: psycopg.Connection, api_pool: ConnectionPool, tenant: Tenant, status: str
) -> None:
    run_id = add_run(admin, tenant, as_of=EXPIRED, status=status)
    draft_id = add_draft(admin, tenant, run_id)

    with (
        pytest.raises(NotAwaitingApprovalError),
        organization_transaction(api_pool, tenant.organization_id) as connection,
    ):
        decide(
            connection,
            tenant.organization_id,
            run_id,
            draft_id,
            decision=Decision.APPROVED,
            actor="Sam",
        )

    assert run_status(admin, run_id) == status
    assert decisions(admin, run_id) == []


def test_a_decision_on_an_unknown_draft_saves_nothing(
    admin: psycopg.Connection,
    api_pool: ConnectionPool,
    tenant: Tenant,
    paused: tuple[UUID, UUID],
) -> None:
    """The run has already been put back in the queue when this fails, so that must be undone."""
    run_id, _ = paused
    other_run = add_run(admin, tenant, as_of=EXPIRED)

    for draft_id in (uuid4(), add_draft(admin, tenant, other_run)):
        with (
            pytest.raises(DraftNotFoundError),
            organization_transaction(api_pool, tenant.organization_id) as connection,
        ):
            decide(
                connection,
                tenant.organization_id,
                run_id,
                draft_id,
                decision=Decision.APPROVED,
                actor="Sam",
            )

    assert run_status(admin, run_id) == "awaiting_approval"
    assert decisions(admin, run_id) == job_statuses(admin, run_id) == events(admin, run_id) == []


def test_another_organization_cannot_decide(
    admin: psycopg.Connection, api_pool: ConnectionPool, paused: tuple[UUID, UUID]
) -> None:
    run_id, draft_id = paused
    theirs = create_tenant(admin, "Theirs")

    with (
        pytest.raises(NotAwaitingApprovalError),
        organization_transaction(api_pool, theirs.organization_id) as connection,
    ):
        decide(
            connection,
            theirs.organization_id,
            run_id,
            draft_id,
            decision=Decision.APPROVED,
            actor="Sam",
        )

    assert run_status(admin, run_id) == "awaiting_approval"
