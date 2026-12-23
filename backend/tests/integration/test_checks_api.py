"""Trying a failed check again."""

from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import psycopg
import pytest
from api_client import signed_in
from fastapi.testclient import TestClient
from runs import IN_FORCE, add_run, events, job_statuses, run_status
from tenants import Tenant, create_tenant

from tests.auth_server import AuthServer


@pytest.fixture
def headers(auth: AuthServer, tenant: Tenant) -> dict[str, str]:
    return signed_in(auth, tenant.user_id)


def add_failed_run(admin: psycopg.Connection, tenant: Tenant, reason: str | None) -> UUID:
    run_id = add_run(admin, tenant, as_of=IN_FORCE, status="failed")
    admin.execute("UPDATE app.check_runs SET failure_reason = %s WHERE id = %s", [reason, run_id])
    return run_id


@pytest.mark.parametrize(
    "reason",
    [None, "rate_limited", "quota_used_up", "unavailable", "storage_unavailable", "rejected"],
)
def test_a_failed_check_can_be_tried_again(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    reason: str | None,
) -> None:
    run_id = add_failed_run(admin, tenant, reason)
    vendor = client.get(f"/vendors/{tenant.vendor_id}", headers=headers).json()
    assert vendor["checks"][0]["can_retry"]

    response = client.post(f"/checks/{run_id}/retry", headers=headers)

    assert response.status_code == 204
    assert run_status(admin, run_id) == "queued"
    assert job_statuses(admin, run_id) == ["queued"]
    assert events(admin, run_id) == ["check_retried"]
    check = client.get(f"/vendors/{tenant.vendor_id}", headers=headers).json()["checks"][0]
    assert (check["failure_reason"], check["can_retry"]) == (None, False)


@pytest.mark.parametrize(
    "reason",
    [
        "too_large",
        "too_long",
        "encrypted",
        "scanned",
        "filled_form",
        "no_text",
        "too_complex",
        "unreadable",
        "file_missing",
        "file_changed",
    ],
)
def test_a_file_that_cannot_be_read_needs_another_upload(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    reason: str,
) -> None:
    run_id = add_failed_run(admin, tenant, reason)
    vendor = client.get(f"/vendors/{tenant.vendor_id}", headers=headers).json()
    assert not vendor["checks"][0]["can_retry"]

    response = client.post(f"/checks/{run_id}/retry", headers=headers)

    assert (response.status_code, response.json()["code"]) == (409, "cannot_retry")
    assert (run_status(admin, run_id), job_statuses(admin, run_id)) == ("failed", [])


@pytest.mark.parametrize(
    "status", ["queued", "awaiting_confirmation", "awaiting_approval", "completed"]
)
def test_only_a_failed_check_can_be_tried_again(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    status: str,
) -> None:
    run_id = add_run(admin, tenant, as_of=IN_FORCE, status=status)

    response = client.post(f"/checks/{run_id}/retry", headers=headers)

    assert (response.status_code, response.json()["code"]) == (409, "cannot_retry")
    assert (run_status(admin, run_id), job_statuses(admin, run_id)) == (status, [])


def test_a_check_can_be_tried_again_three_times(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    run_id = add_failed_run(admin, tenant, "invalid_reply")

    def retry() -> int:
        admin.execute("UPDATE app.check_runs SET status = 'failed' WHERE id = %s", [run_id])
        admin.execute("UPDATE app.jobs SET status = 'failed' WHERE check_run_id = %s", [run_id])
        return client.post(f"/checks/{run_id}/retry", headers=headers).status_code

    assert [retry() for _ in range(4)] == [204, 204, 204, 409]
    assert not client.get(f"/checks/{run_id}", headers=headers).json()["can_retry"]


def test_two_people_trying_again_at_once_start_one_job(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    run_id = add_failed_run(admin, tenant, "rate_limited")

    def retry(_attempt: int) -> int:
        return client.post(f"/checks/{run_id}/retry", headers=headers).status_code

    with ThreadPoolExecutor(2) as people:
        assert sorted(people.map(retry, range(2))) == [204, 409]
    assert job_statuses(admin, run_id) == ["queued"]


def test_another_organizations_check_does_not_exist(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str]
) -> None:
    theirs = add_failed_run(admin, create_tenant(admin, "Theirs"), "rate_limited")

    for run_id in (theirs, uuid4()):
        response = client.post(f"/checks/{run_id}/retry", headers=headers)
        assert (response.status_code, response.json()["code"]) == (404, "not_found")

    assert (run_status(admin, theirs), job_statuses(admin, theirs)) == ("failed", [])
