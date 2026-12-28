"""Uploading a certificate saves its file and starts its check, or leaves nothing behind."""

import asyncio
import hashlib
import re
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, time, timedelta
from uuid import UUID, uuid4

import psycopg
import pytest
from api_client import MemoryStorage, client_for, signed_in
from fastapi import Request
from fastapi.testclient import TestClient
from tenants import Tenant, create_tenant

from coverlane.api import vendors
from coverlane.api.uploads import UploadTooLargeError, read_upload
from coverlane.application.storage import MAX_FILE_BYTES
from tests.auth_server import AuthServer

PDF = b"%PDF-1.7\nexample"
AS_OF = "2027-03-01"


@pytest.fixture
def storage() -> MemoryStorage:
    return MemoryStorage()


@pytest.fixture
def client(api_url: str, auth: AuthServer, storage: MemoryStorage) -> Iterator[TestClient]:
    with client_for(api_url, auth.url, storage) as client:
        yield client


@pytest.fixture
def headers(auth: AuthServer, tenant: Tenant) -> dict[str, str]:
    return signed_in(auth, tenant.user_id) | {"Content-Type": "application/pdf"}


def path_for(vendor_id: UUID, as_of: str = AS_OF) -> str:
    return f"/vendors/{vendor_id}/certificates?as_of={as_of}"


def saved(admin: psycopg.Connection) -> tuple[int, ...]:
    """Count the rows that an upload adds to."""
    [counts] = admin.execute(
        """
        SELECT (SELECT count(*) FROM app.certificates), (SELECT count(*) FROM app.check_runs),
               (SELECT count(*) FROM app.jobs), (SELECT count(*) FROM app.audit_events)
        """
    ).fetchall()
    return counts


def previous_run(admin: psycopg.Connection, run_id: str) -> UUID | None:
    [(previous_run_id,)] = admin.execute(
        "SELECT previous_run_id FROM app.check_runs WHERE id = %s", [run_id]
    ).fetchall()
    return previous_run_id


def test_an_upload_saves_the_file_and_queues_its_check(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    storage: MemoryStorage,
) -> None:
    response = client.post(path_for(tenant.vendor_id), content=PDF, headers=headers)

    assert response.status_code == 201
    check = response.json()
    assert (check["status"], check["as_of"], check["can_retry"]) == ("queued", AS_OF, False)
    rows = admin.execute(
        """
        SELECT certificate.storage_path, certificate.sha256, certificate.vendor_id, job.status,
               event.actor, event.action
        FROM app.check_runs AS run
        JOIN app.certificates AS certificate ON certificate.id = run.certificate_id
        JOIN app.jobs AS job ON job.check_run_id = run.id
        JOIN app.audit_events AS event ON event.check_run_id = run.id
        WHERE run.id = %s
        """,
        [check["id"]],
    ).fetchall()
    [path] = storage.files
    assert rows == [
        (
            path,
            hashlib.sha256(PDF).hexdigest(),
            tenant.vendor_id,
            "queued",
            str(tenant.user_id),
            "check_started",
        )
    ]
    assert storage.files[path] == PDF
    vendor = client.get(f"/vendors/{tenant.vendor_id}", headers=headers).json()
    assert vendor["checks"][0] == check | {"issues": None, "changes": None}


def test_the_path_starts_with_the_organization_and_is_never_reused(
    client: TestClient, headers: dict[str, str], tenant: Tenant, storage: MemoryStorage
) -> None:
    for _ in range(2):
        client.post(path_for(tenant.vendor_id), content=PDF, headers=headers)

    assert len(storage.files) == 2
    for path in storage.files:
        assert re.fullmatch(rf"{tenant.organization_id}/[0-9a-f-]{{36}}\.pdf", path)


def test_a_new_certificate_follows_the_vendors_newest_check_with_a_result(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    def upload() -> str:
        return client.post(path_for(tenant.vendor_id), content=PDF, headers=headers).json()["id"]

    def set_status(run_id: object, status: str) -> None:
        admin.execute("UPDATE app.check_runs SET status = %s WHERE id = %s", [status, run_id])

    def add_result(run_id: str) -> None:
        admin.execute(
            """
            INSERT INTO app.field_confirmations
              (organization_id, check_run_id, field_values, confirmed_by)
            VALUES (%s, %s, '{}', 'Sam')
            """,
            [tenant.organization_id, run_id],
        )
        admin.execute(
            """
            INSERT INTO app.findings (organization_id, check_run_id, rule, outcome, reason, fields)
            VALUES (%s, %s, 'insured_name', 'pass', 'Fine.', '{insured_name}')
            """,
            [tenant.organization_id, run_id],
        )

    # The vendor often sends a new certificate before anyone has decided on the email.
    set_status(tenant.check_run_id, "awaiting_approval")
    first = upload()
    assert previous_run(admin, first) == tenant.check_run_id

    second = upload()
    assert previous_run(admin, second) == tenant.check_run_id, "the first has no result yet"

    add_result(first)
    set_status(first, "completed")
    set_status(second, "failed")
    assert previous_run(admin, upload()) == UUID(first)


def test_a_user_can_upload_only_so_many_certificates_a_day(
    admin: psycopg.Connection,
    client: TestClient,
    auth: AuthServer,
    headers: dict[str, str],
    tenant: Tenant,
    storage: MemoryStorage,
) -> None:
    def upload(_attempt: int = 0) -> int:
        return client.post(path_for(tenant.vendor_id), content=PDF, headers=headers).status_code

    # The same person as a guest, because only a demo has samples.
    guest = {"Authorization": f"Bearer {auth.token(tenant.user_id, is_anonymous=True)}"}
    for _ in range(4):
        assert upload() == 201
    # The last one is contested, and a sample is not an upload.
    sample = client.post(
        f"/vendors/{tenant.vendor_id}/samples", json={"sample": "expired"}, headers=guest
    )
    assert sample.status_code == 201
    with ThreadPoolExecutor(4) as threads:
        statuses = sorted(threads.map(upload, range(4)))

    assert statuses == [201, 429, 429, 429]
    assert len(storage.files) == 5, "a refused file is not kept"

    response = client.post(path_for(tenant.vendor_id), content=PDF, headers=headers)
    assert response.json()["code"] == "upload_limit"

    admin.execute(
        "UPDATE app.audit_events SET created_at = date_trunc('day', now(), 'UTC') - interval '1 s'"
    )
    assert upload() == 201, "a new day has begun"


def test_the_vendor_page_knows_how_many_uploads_are_left(
    api_url: str, auth: AuthServer, headers: dict[str, str], tenant: Tenant, storage: MemoryStorage
) -> None:
    with client_for(api_url, auth.url, storage, uploads_per_day=2) as client:

        def uploads() -> dict[str, object]:
            return client.get(f"/vendors/{tenant.vendor_id}", headers=headers).json()["uploads"]

        def upload() -> int:
            return client.post(path_for(tenant.vendor_id), content=PDF, headers=headers).status_code

        before = uploads()
        assert (before["limit"], before["left"]) == (2, 2)
        again = datetime.fromisoformat(str(before["again_at"]))
        assert again.astimezone(UTC).time() == time(0)
        assert timedelta(0) < again - datetime.now(UTC) <= timedelta(days=1)

        assert upload() == 201
        assert uploads()["left"] == 1
        assert upload() == 201
        assert uploads()["left"] == 0
        assert upload() == 429

    # A smaller setting applies at once, also to who is already past it.
    with client_for(api_url, auth.url, storage, uploads_per_day=1) as client:
        assert (uploads()["limit"], uploads()["left"]) == (1, 0)


def test_a_guest_has_no_uploads(client: TestClient, auth: AuthServer, tenant: Tenant) -> None:
    guest = {"Authorization": f"Bearer {auth.token(tenant.user_id, is_anonymous=True)}"}

    assert client.get(f"/vendors/{tenant.vendor_id}", headers=guest).json()["uploads"] is None


def test_each_user_has_their_own_limit(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer, tenant: Tenant
) -> None:
    for user in (tenant, create_tenant(admin, "Theirs")):
        headers = signed_in(auth, user.user_id)
        for _ in range(5):
            response = client.post(path_for(user.vendor_id), content=PDF, headers=headers)
            assert response.status_code == 201


def test_the_first_certificate_follows_nothing(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    admin.execute("DELETE FROM app.findings WHERE check_run_id = %s", [tenant.check_run_id])

    response = client.post(path_for(tenant.vendor_id), content=PDF, headers=headers)

    assert previous_run(admin, response.json()["id"]) is None


@pytest.mark.parametrize(
    ("body", "status", "code"),
    [
        pytest.param(b"", 422, "not_a_pdf", id="empty"),
        pytest.param(b"PK\x03\x04 a Word file", 422, "not_a_pdf", id="not a PDF"),
        pytest.param(PDF + b"0" * MAX_FILE_BYTES, 413, "file_too_large", id="too large"),
    ],
)
def test_an_unusable_file_is_refused(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    storage: MemoryStorage,
    body: bytes,
    status: int,
    code: str,
) -> None:
    before = saved(admin)

    response = client.post(path_for(tenant.vendor_id), content=body, headers=headers)

    assert (response.status_code, response.json()["code"]) == (status, code)
    assert (saved(admin), storage.files) == (before, {})


def test_the_largest_allowed_file_is_accepted(
    client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    body = PDF.ljust(MAX_FILE_BYTES, b"0")

    response = client.post(path_for(tenant.vendor_id), content=body, headers=headers)

    assert response.status_code == 201


def test_reading_stops_at_the_limit_whatever_length_the_caller_states() -> None:
    received = 0

    async def receive() -> dict[str, object]:
        nonlocal received
        received += 1
        return {"type": "http.request", "body": b"0" * 1024 * 1024, "more_body": True}

    request = Request({"type": "http", "headers": [(b"content-length", b"10")]}, receive)

    with pytest.raises(UploadTooLargeError):
        asyncio.run(read_upload(request))
    assert received == 5


@pytest.mark.parametrize("as_of", ["", "soon", "2027-02-30", "0202-03-01", "9999-01-01"])
def test_the_check_date_must_make_sense(
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    storage: MemoryStorage,
    as_of: str,
) -> None:
    response = client.post(path_for(tenant.vendor_id, as_of), content=PDF, headers=headers)

    assert (response.status_code, response.json()["code"]) == (422, "invalid_request")
    assert storage.files == {}


def test_nothing_is_saved_for_another_organizations_vendor(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    storage: MemoryStorage,
) -> None:
    theirs = create_tenant(admin, "Theirs")
    before = saved(admin)

    for vendor_id in (theirs.vendor_id, uuid4()):
        response = client.post(path_for(vendor_id), content=PDF, headers=headers)
        assert (response.status_code, response.json()["code"]) == (404, "not_found")

    assert (saved(admin), storage.files) == (before, {})


def test_without_storage_no_check_is_started(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    storage: MemoryStorage,
) -> None:
    before = saved(admin)
    storage.broken = {"save"}

    response = client.post(path_for(tenant.vendor_id), content=PDF, headers=headers)

    assert (response.status_code, response.json()["code"]) == (503, "unavailable")
    assert saved(admin) == before


@pytest.mark.parametrize("broken", [set[str](), {"delete"}], ids=["deleted", "delete fails too"])
def test_a_file_whose_check_was_refused_is_deleted(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    storage: MemoryStorage,
    broken: set[str],
) -> None:
    admin.execute("TRUNCATE app.requirement_sets CASCADE")
    storage.broken = broken

    response = client.post(path_for(tenant.vendor_id), content=PDF, headers=headers)

    assert (response.status_code, response.json()["code"]) == (409, "no_requirements")
    assert len(storage.files) == len(broken)


def test_the_file_is_kept_if_the_check_might_have_been_saved(
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    storage: MemoryStorage,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A connection lost during the commit does not say whether the rows were saved."""

    def lose_connection(*_args: object) -> None:
        raise psycopg.OperationalError

    monkeypatch.setattr(vendors, "start_check", lose_connection)

    response = client.post(path_for(tenant.vendor_id), content=PDF, headers=headers)

    assert response.status_code == 503
    assert list(storage.files.values()) == [PDF]


def test_a_failed_upload_leaks_nothing_into_the_logs(
    api_url: str, auth: AuthServer, tenant: Tenant, capsys: pytest.CaptureFixture[str]
) -> None:
    headers = signed_in(auth, tenant.user_id)
    # The address of the stand-in for Supabase Auth, which has no storage.
    with client_for(api_url, auth.url) as client:
        response = client.post(path_for(tenant.vendor_id), content=PDF, headers=headers)

    assert response.status_code == 503
    output = capsys.readouterr()
    assert "storage_re" in output.out, "the test must see the logs"
    for text in ("sb_secret", "Northwind", "office@example.com", "%PDF"):
        assert text not in output.out + output.err
