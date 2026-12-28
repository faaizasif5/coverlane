"""A sample's run can be broken once on purpose, recovers by itself, and disturbs no other run."""

from collections.abc import Iterator
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from api_client import client_for
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool
from recorded import run_check
from runs import EXPIRED, IN_FORCE, add_job, add_run, events, inbox, outbox, run_status
from sample_checks import UNUSED, approve, confirm, sample_worker, start
from tenants import Tenant

from coverlane.application import fields as fields_module
from coverlane.application.jobs import MAX_ATTEMPTS, ClaimedJob
from coverlane.application.samples import Sample
from coverlane.worker.faults import SimulatedCrashError
from coverlane.worker.runner import JobOutcome, Worker
from tests.auth_server import AuthServer

WHILE_READING = ["pdf_timeout", "damaged_reply", "worker_crash"]
FAULTS = [*WHILE_READING, "lost_email_reply"]


@pytest.fixture
def client(api_url: str, auth: AuthServer) -> Iterator[TestClient]:
    with client_for(api_url, auth.url, UNUSED, demo_enabled=True, break_it_enabled=True) as client:
        client.headers["Authorization"] = f"Bearer {auth.token(uuid4(), is_anonymous=True)}"
        yield client


@pytest.fixture
def vendor_id(client: TestClient) -> str:
    return client.post("/demo").json()["vendor_id"]


@pytest.fixture
def worker(worker_pool: ConnectionPool) -> Worker:
    return sample_worker(worker_pool)


def skip_waiting(admin: psycopg.Connection) -> None:
    """Let the time pass until the broken run is picked up again."""
    admin.execute("UPDATE app.jobs SET available_at = now() WHERE status = 'queued'")
    admin.execute("UPDATE app.jobs SET lease_expires_at = now() WHERE status = 'running'")


def steps(client: TestClient, check_id: str) -> list[str]:
    run = client.get(f"/checks/{check_id}/run").json()
    return [step["action"] for step in run["steps"]]


def saved_fields(admin: psycopg.Connection, check_id: str) -> int:
    query = "SELECT count(*) FROM app.extracted_fields WHERE check_run_id = %s"
    [(count,)] = admin.execute(query, [check_id]).fetchall()
    return count


@pytest.mark.parametrize("fault", FAULTS)
def test_a_broken_run_recovers_and_sends_one_email(
    admin: psycopg.Connection, client: TestClient, worker: Worker, vendor_id: str, fault: str
) -> None:
    check_id = start(client, vendor_id, "expired", fault)
    worker.run_next_job()
    if fault in WHILE_READING:
        skip_waiting(admin)
        worker.run_next_job()
    confirm(client, check_id, {})
    worker.run_next_job()
    approve(client, check_id)
    worker.run_next_job()
    if fault == "lost_email_reply":
        assert inbox(admin, UUID(check_id)) == ["office@example.com"]
        assert outbox(admin, UUID(check_id)) == ["pending"]
        skip_waiting(admin)
        worker.run_next_job()

    run: dict[str, Any] = client.get(f"/checks/{check_id}/run").json()
    assert (run["status"], run["fault"], run["inbox_messages"]) == ("completed", fault, 1)
    assert inbox(admin, UUID(check_id)) == ["office@example.com"]
    assert outbox(admin, UUID(check_id)) == ["sent"]
    happened = steps(client, check_id)
    for action in ("fault_happened", "run_continued", "fields_extracted", "email_sent"):
        assert happened.count(action) == 1
    assert happened.index("run_continued") == happened.index("fault_happened") + 1


@pytest.mark.parametrize("fault", ["pdf_timeout", "damaged_reply"])
def test_nothing_is_saved_until_the_certificate_was_read_well(
    admin: psycopg.Connection, client: TestClient, worker: Worker, vendor_id: str, fault: str
) -> None:
    check_id = start(client, vendor_id, "expired", fault)

    worker.run_next_job()

    assert saved_fields(admin, check_id) == 0
    assert run_status(admin, UUID(check_id)) == "queued"
    assert steps(client, check_id) == ["check_started", "fault_happened"]
    assert not worker.run_next_job(), "it should wait before it tries again"


def test_a_crashed_run_waits_for_its_lease_and_keeps_what_was_saved(
    admin: psycopg.Connection,
    client: TestClient,
    worker: Worker,
    vendor_id: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    check_id = start(client, vendor_id, "expired", "worker_crash")
    worker.run_next_job()

    fields = saved_fields(admin, check_id)
    assert fields > 0
    job = admin.execute(
        """
        SELECT status, attempts, lease_expires_at - now() BETWEEN '5 seconds' AND '10 seconds'
        FROM app.jobs WHERE check_run_id = %s
        """,
        [check_id],
    ).fetchone()
    assert job == ("running", 1, True)
    assert not worker.run_next_job(), "nobody may take it over yet"

    def read_again(_sample: Sample) -> bytes:
        pytest.fail("the PDF was read again")

    skip_waiting(admin)
    monkeypatch.setattr(fields_module, "sample_pdf", read_again)
    worker.run_next_job()

    assert run_status(admin, UUID(check_id)) == "awaiting_confirmation"
    assert saved_fields(admin, check_id) == fields


@pytest.mark.parametrize("fault", WHILE_READING)
@pytest.mark.parametrize("broken_first", [True, False])
def test_a_fault_never_reaches_another_run(
    admin: psycopg.Connection,
    client: TestClient,
    worker_pool: ConnectionPool,
    vendor_id: str,
    tenant: Tenant,
    fault: str,
    broken_first: bool,
) -> None:
    worker = Worker(worker_pool, run_check)
    if broken_first:
        start(client, vendor_id, "expired", fault)
    run_id = add_run(admin, tenant, as_of=IN_FORCE)
    add_job(admin, tenant, run_id)
    if not broken_first:
        start(client, vendor_id, "expired", fault)

    # The same worker, right after the fault.
    assert worker.run_next_job()
    assert worker.run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert events(admin, run_id) == ["certificate_evaluated", "check_completed"]
    attempts = admin.execute("SELECT attempts FROM app.jobs WHERE check_run_id = %s", [run_id])
    assert attempts.fetchone() == (1,)


def test_a_normal_run_that_fails_and_recovers_says_nothing_of_faults(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    run_id = add_run(admin, tenant, as_of=EXPIRED)
    add_job(admin, tenant, run_id)
    admin.execute("UPDATE app.jobs SET attempts = 1 WHERE check_run_id = %s", [run_id])

    Worker(worker_pool, run_check).run_next_job()

    assert run_status(admin, run_id) == "awaiting_approval"
    assert "run_continued" not in events(admin, run_id)


@pytest.mark.usefixtures("admin")
def test_only_a_known_fault_can_be_chosen(client: TestClient, vendor_id: str) -> None:
    response = client.post(
        f"/vendors/{vendor_id}/samples", json={"sample": "expired", "fault": "drop_tables"}
    )

    assert (response.status_code, response.json()["code"]) == (422, "invalid_request")


@pytest.mark.parametrize("enabled", [True, False])
def test_a_run_can_be_broken_only_if_that_is_turned_on(
    admin: psycopg.Connection, api_url: str, auth: AuthServer, enabled: bool
) -> None:
    with client_for(
        api_url, auth.url, UNUSED, demo_enabled=True, break_it_enabled=enabled
    ) as client:
        client.headers["Authorization"] = f"Bearer {auth.token(uuid4(), is_anonymous=True)}"
        vendor_id = client.post("/demo").json()["vendor_id"]
        check_id = start(client, vendor_id, "expired")
        run = client.get(f"/checks/{check_id}/run").json()
        broken = client.post(
            f"/vendors/{vendor_id}/samples", json={"sample": "expired", "fault": "pdf_timeout"}
        )

    assert (run["can_break"], run["fault"]) == (enabled, None)
    assert broken.status_code == (201 if enabled else 403)
    assert admin.execute("SELECT count(*) FROM app.check_runs").fetchone() == (1 + enabled,)


def test_nobody_with_an_account_can_break_a_run(
    admin: psycopg.Connection, api_url: str, auth: AuthServer, tenant: Tenant
) -> None:
    with client_for(api_url, auth.url, UNUSED, break_it_enabled=True) as client:
        guest = auth.token(tenant.user_id, is_anonymous=True)
        client.headers["Authorization"] = f"Bearer {guest}"
        # An account can still have one from when it could start samples.
        check_id = start(client, str(tenant.vendor_id), "expired")
        client.headers["Authorization"] = f"Bearer {auth.token(tenant.user_id)}"
        run = client.get(f"/checks/{check_id}/run").json()
        broken = client.post(
            f"/vendors/{tenant.vendor_id}/samples",
            json={"sample": "expired", "fault": "pdf_timeout"},
        )

    assert run["can_break"] is False
    assert (broken.status_code, broken.json()["code"]) == (403, "guests_only")


def test_an_uploaded_certificate_cannot_be_broken(
    admin: psycopg.Connection, api_url: str, auth: AuthServer, tenant: Tenant
) -> None:
    run_id = add_run(admin, tenant, as_of=IN_FORCE)
    with client_for(api_url, auth.url, break_it_enabled=True) as client:
        client.headers["Authorization"] = f"Bearer {auth.token(tenant.user_id, is_anonymous=True)}"
        run = client.get(f"/checks/{run_id}/run").json()

    assert run["can_break"] is False


def test_a_crashed_run_that_someone_else_took_over_does_not_stop_the_worker(
    admin: psycopg.Connection, client: TestClient, worker_pool: ConnectionPool, vendor_id: str
) -> None:
    check_id = start(client, vendor_id, "expired", "worker_crash")

    def lose_the_lease_and_crash(_pool: ConnectionPool, _job: ClaimedJob) -> JobOutcome:
        admin.execute(
            "UPDATE app.jobs SET lease_token = gen_random_uuid(), lease_owner = 'another worker'"
        )
        raise SimulatedCrashError

    assert Worker(worker_pool, lose_the_lease_and_crash).run_next_job()

    job = admin.execute(
        """
        SELECT lease_owner, lease_expires_at > now() + interval '30 seconds'
        FROM app.jobs WHERE check_run_id = %s
        """,
        [check_id],
    ).fetchone()
    assert job == ("another worker", True)


@pytest.mark.parametrize("fault", WHILE_READING)
def test_a_fault_never_uses_up_the_last_attempt(
    admin: psycopg.Connection, client: TestClient, worker: Worker, vendor_id: str, fault: str
) -> None:
    check_id = start(client, vendor_id, "expired", fault)
    admin.execute("UPDATE app.jobs SET attempts = %s", [MAX_ATTEMPTS - 1])

    worker.run_next_job()

    assert run_status(admin, UUID(check_id)) == "awaiting_confirmation"
    assert "fault_happened" not in steps(client, check_id)
