"""The steps of a run, once and as a live stream, through the API."""

import json
import threading
import time
from collections.abc import Generator, Iterator
from contextlib import contextmanager
from typing import Any
from uuid import UUID, uuid4

import httpx
import psycopg
import pytest
import uvicorn
from api_client import client_for, signed_in
from fastapi import FastAPI
from fastapi.testclient import TestClient
from processes import wait_until
from pydantic import SecretStr
from runs import EXPIRED, IN_FORCE, add_run
from tenants import Tenant, create_tenant

from coverlane.api.app import build_app
from coverlane.api.run_streams import RunStreams
from coverlane.application.audit import SYSTEM
from coverlane.settings import ApiSettings
from tests.auth_server import AuthServer
from tests.storage_server import SECRET_KEY


@pytest.fixture
def headers(auth: AuthServer, tenant: Tenant) -> dict[str, str]:
    return signed_in(auth, tenant.user_id)


@pytest.fixture
def run_id(admin: psycopg.Connection, tenant: Tenant) -> UUID:
    return add_run(admin, tenant, as_of=IN_FORCE)


def add_event(
    admin: psycopg.Connection, tenant: Tenant, run_id: UUID, action: str, actor: str = SYSTEM
) -> None:
    admin.execute(
        """
        INSERT INTO app.audit_events (organization_id, check_run_id, actor, action)
        VALUES (%s, %s, %s, %s)
        """,
        [tenant.organization_id, run_id, actor, action],
    )


def set_status(admin: psycopg.Connection, run_id: UUID, status: str) -> None:
    admin.execute("UPDATE app.check_runs SET status = %s WHERE id = %s", [status, run_id])


def snapshots(lines: Iterator[str]) -> Iterator[dict[str, Any]]:
    return (json.loads(line.removeprefix("data: ")) for line in lines if line.startswith("data: "))


def actions(run: dict[str, Any]) -> list[str]:
    return [step["action"] for step in run["steps"]]


@contextmanager
def serving(app: FastAPI) -> Generator[str]:
    """Serve over real HTTP, because the test client waits for the end of a response."""
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_config=None))
    thread = threading.Thread(target=server.run)
    thread.start()
    try:
        wait_until(lambda: server.started)
        port = server.servers[0].sockets[0].getsockname()[1]
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        assert not thread.is_alive(), "a stream kept the server from stopping"


@pytest.fixture
def app(api_url: str, auth: AuthServer) -> FastAPI:
    return build_app(
        ApiSettings(
            api_database_url=SecretStr(api_url),
            supabase_url=auth.url,
            supabase_secret_key=SecretStr(SECRET_KEY),
        )
    )


def test_a_run_lists_its_steps_and_who_did_them(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    run_id: UUID,
) -> None:
    add_event(admin, tenant, run_id, "fields_extracted")
    add_event(admin, tenant, run_id, "fields_confirmed", actor=str(tenant.user_id))
    add_event(admin, tenant, run_id, "email_approved", actor=str(uuid4()))

    response = client.get(f"/checks/{run_id}/run", headers=headers)

    assert response.status_code == 200
    run = response.json()
    assert (run["id"], run["status"]) == (str(run_id), "queued")
    assert run["vendor"] == {
        "id": str(tenant.vendor_id),
        "name": "Northwind Example Roofing LLC",
    }
    assert [(step["action"], step["by"]) for step in run["steps"]] == [
        ("fields_extracted", "coverlane"),
        ("fields_confirmed", "you"),
        ("email_approved", "another_person"),
    ]
    assert str(tenant.user_id) not in response.text


def test_a_run_counts_corrected_fields_and_knows_of_issues(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
) -> None:
    # Every field was reported missing, and 12 of them were then typed by a person.
    run_id = add_run(admin, tenant, as_of=EXPIRED)
    path = f"/checks/{run_id}/run"
    run = client.get(path, headers=headers).json()
    assert (run["corrected_fields"], run["has_issues"]) == (12, None)

    admin.execute(
        """
        INSERT INTO app.findings (organization_id, check_run_id, rule, outcome, reason, fields)
        VALUES (%s, %s, 'insured_name', 'issue', 'Wrong.', '{insured_name}')
        """,
        [tenant.organization_id, run_id],
    )
    assert client.get(path, headers=headers).json()["has_issues"] is True
    admin.execute("UPDATE app.findings SET outcome = 'pass' WHERE check_run_id = %s", [run_id])
    assert client.get(path, headers=headers).json()["has_issues"] is False


def test_a_change_while_a_run_is_read_shows_completely_or_not_at_all(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    run_id: UUID,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Otherwise the page could keep an old status, because it already has the newest step."""
    from coverlane.application import runs

    original = runs.get_vendor

    def finishes_meanwhile(*arguments: Any) -> object:  # noqa: ANN401
        set_status(admin, run_id, "completed")
        add_event(admin, tenant, run_id, "check_completed")
        return original(*arguments)

    # It is read between the status and the steps.
    monkeypatch.setattr(runs, "get_vendor", finishes_meanwhile)
    run = client.get(f"/checks/{run_id}/run", headers=headers).json()

    assert (run["status"], actions(run)) == ("queued", [])


@pytest.mark.parametrize("status", ["completed", "failed"])
def test_the_stream_of_a_finished_run_ends_after_one_snapshot(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    run_id: UUID,
    status: str,
) -> None:
    add_event(admin, tenant, run_id, "check_started")
    set_status(admin, run_id, status)

    response = client.get(f"/checks/{run_id}/run/events", headers=headers)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    [snapshot] = snapshots(response.iter_lines())
    assert snapshot == client.get(f"/checks/{run_id}/run", headers=headers).json()


def test_the_stream_sends_each_change_while_it_happens(
    admin: psycopg.Connection,
    app: FastAPI,
    headers: dict[str, str],
    tenant: Tenant,
    run_id: UUID,
) -> None:
    app.state.run_streams = RunStreams(interval_seconds=0.05, max_seconds=15)
    add_event(admin, tenant, run_id, "check_started")

    with (
        serving(app) as url,
        httpx.stream("GET", f"{url}/checks/{run_id}/run/events", headers=headers) as response,
    ):
        received = snapshots(response.iter_lines())
        assert actions(next(received)) == ["check_started"]
        add_event(admin, tenant, run_id, "fields_extracted")
        assert actions(next(received)) == ["check_started", "fields_extracted"]
        # Only the status changes.
        set_status(admin, run_id, "awaiting_confirmation")
        assert next(received)["status"] == "awaiting_confirmation"
        set_status(admin, run_id, "completed")
        assert next(received)["status"] == "completed"
        assert list(received) == [], "the stream must end with the run"


def test_a_stream_ends_after_its_time_and_a_new_one_has_everything(
    admin: psycopg.Connection,
    app: FastAPI,
    headers: dict[str, str],
    tenant: Tenant,
    run_id: UUID,
) -> None:
    app.state.run_streams = RunStreams(interval_seconds=0.02, max_seconds=0.1)
    path = f"/checks/{run_id}/run/events"
    with TestClient(app) as client:
        add_event(admin, tenant, run_id, "check_started")
        [first] = snapshots(client.get(path, headers=headers).iter_lines())
        # Saved while no stream is open.
        add_event(admin, tenant, run_id, "fields_extracted")
        [second] = snapshots(client.get(path, headers=headers).iter_lines())

    assert actions(first) == ["check_started"]
    assert actions(second) == ["check_started", "fields_extracted"]


def test_only_so_many_streams_run_at_once(
    app: FastAPI, headers: dict[str, str], run_id: UUID
) -> None:
    app.state.run_streams = RunStreams(interval_seconds=0.05, max_streams=1, max_seconds=15)
    with serving(app) as url:
        events = f"{url}/checks/{run_id}/run/events"
        with httpx.stream("GET", events, headers=headers) as open_stream:
            # Kept, because the stream closes once nothing refers to its lines.
            lines = open_stream.iter_lines()
            next(lines)

            refused = httpx.get(events, headers=headers)
            assert (refused.status_code, refused.json()["code"]) == (503, "too_many_streams")
            # The page can still ask for the steps.
            assert httpx.get(f"{url}/checks/{run_id}/run", headers=headers).status_code == 200

        # Closing the browser makes room for the next one.
        def is_accepted() -> bool:
            with httpx.stream("GET", events, headers=headers) as response:
                return response.status_code == 200

        wait_until(is_accepted)


def test_a_refused_request_does_not_use_up_a_stream(
    app: FastAPI, headers: dict[str, str], admin: psycopg.Connection, run_id: UUID
) -> None:
    app.state.run_streams = RunStreams(max_streams=1)
    set_status(admin, run_id, "completed")
    with TestClient(app) as client:
        for _ in range(3):
            assert client.get(f"/checks/{uuid4()}/run/events", headers=headers).status_code == 404
            assert client.get(f"/checks/{run_id}/run/events").status_code == 401
        for _ in range(3):
            response = client.get(f"/checks/{run_id}/run/events", headers=headers)
            assert response.status_code == 200


def test_a_stream_ends_quietly_when_the_database_is_lost(
    api_url: str,
    auth: AuthServer,
    headers: dict[str, str],
    run_id: UUID,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from coverlane.api import checks

    reads = 0

    def fails_later(*_arguments: object) -> object:
        nonlocal reads
        reads += 1
        if reads > 1:
            raise psycopg.OperationalError("connection to 10.0.0.1 failed for Northwind")
        return original(*_arguments)  # pyright: ignore[reportArgumentType]

    original = checks.get_run
    with client_for(api_url, auth.url) as client:
        monkeypatch.setattr(checks, "get_run", fails_later)
        response = client.get(f"/checks/{run_id}/run/events", headers=headers)

    assert response.status_code == 200
    output = capsys.readouterr()
    assert "run_stream_lost" in output.out
    assert "Northwind" not in output.out + output.err


def test_another_organizations_runs_do_not_exist(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str]
) -> None:
    theirs = create_tenant(admin, "Theirs")

    for check_id in (theirs.check_run_id, uuid4()):
        for path in ("run", "run/events"):
            response = client.get(f"/checks/{check_id}/{path}", headers=headers)
            assert (response.status_code, response.json()["code"]) == (404, "not_found")


def test_streams_hold_no_connection_between_reads(
    app: FastAPI, headers: dict[str, str], run_id: UUID
) -> None:
    app.state.run_streams = RunStreams(interval_seconds=0.2, max_streams=8, max_seconds=15)
    with serving(app) as url, httpx.Client(headers=headers) as client:
        streams = [client.stream("GET", f"{url}/checks/{run_id}/run/events") for _ in range(8)]
        opened = [stream.__enter__() for stream in streams]
        try:
            # Kept, because a stream closes once nothing refers to its lines.
            lines = [response.iter_lines() for response in opened]
            assert all(next(line).startswith("data: ") for line in lines)
            # More streams than the API has connections, so this would otherwise time out.
            started = time.monotonic()
            assert client.get(f"{url}/checks/{run_id}/run").status_code == 200
            assert time.monotonic() - started < 2
        finally:
            for stream in streams:
                stream.__exit__(None, None, None)
