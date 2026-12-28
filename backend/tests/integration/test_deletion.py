"""Deleting a vendor or a whole workspace removes all of it, and nothing of anyone else's."""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import UUID, uuid4

import psycopg
import pytest
from api_client import MemoryStorage, client_for, signed_in
from fastapi.testclient import TestClient
from processes import wait_until
from psycopg import errors
from psycopg_pool import ConnectionPool
from runs import IN_FORCE, add_job, add_run
from tenants import Tenant, create_tenant
from test_demo_workspaces import add_checkpoint, end, tables, tables_with_rows_of, threads

from coverlane.application.jobs import ClaimedJob, claim_job
from coverlane.infrastructure.database import create_pool, organization_transaction
from tests.auth_server import AuthServer

DELETE_VENDOR = "SELECT app.delete_vendor(%s, %s)"
DELETE_WORKSPACE = "SELECT app.delete_workspace(%s)"
# What belongs to the workspace and not to one of its vendors.
KEPT_WITHOUT_VENDOR = {"organizations", "organization_members", "requirement_sets"}


@pytest.fixture
def storage() -> MemoryStorage:
    return MemoryStorage()


@pytest.fixture
def client(api_url: str, auth: AuthServer, storage: MemoryStorage) -> Iterator[TestClient]:
    with client_for(api_url, auth.url, storage) as client:
        yield client


@pytest.fixture
def ours(admin: psycopg.Connection, storage: MemoryStorage) -> Tenant:
    return with_file(admin, storage, "Ours")


@pytest.fixture
def theirs(admin: psycopg.Connection, storage: MemoryStorage) -> Tenant:
    return with_file(admin, storage, "Theirs")


def with_file(admin: psycopg.Connection, storage: MemoryStorage, name: str) -> Tenant:
    tenant = create_tenant(admin, name)
    path = path_of(tenant)
    admin.execute(
        "UPDATE app.certificates SET storage_path = %s WHERE organization_id = %s",
        [path, tenant.organization_id],
    )
    storage.files[path] = b"%PDF"
    add_checkpoint(admin, tenant.check_run_id)
    return tenant


def path_of(tenant: Tenant) -> str:
    return f"{tenant.organization_id}/one.pdf"


def add_file(admin: psycopg.Connection, tenant: Tenant, storage: MemoryStorage) -> str:
    path = f"{tenant.organization_id}/{uuid4()}.pdf"
    admin.execute(
        """
        INSERT INTO app.certificates (organization_id, vendor_id, storage_path, sha256)
        VALUES (%s, %s, %s, repeat('b', 64))
        """,
        [tenant.organization_id, tenant.vendor_id, path],
    )
    storage.files[path] = b"%PDF"
    return path


def start_job(admin: psycopg.Connection, tenant: Tenant, lease_ends_in: str) -> None:
    run_id = add_run(admin, tenant, as_of=IN_FORCE)
    add_job(admin, tenant, run_id)
    admin.execute(
        """
        UPDATE app.jobs SET status = 'running', lease_owner = 'worker',
               lease_token = gen_random_uuid(), lease_expires_at = now() + %s::interval
        WHERE check_run_id = %s
        """,
        [lease_ends_in, run_id],
    )


def every_table(admin: psycopg.Connection) -> set[str]:
    return {name for name, _ in tables(admin)}


def test_a_vendor_is_deleted_with_everything_about_it(
    admin: psycopg.Connection,
    client: TestClient,
    auth: AuthServer,
    storage: MemoryStorage,
    ours: Tenant,
    theirs: Tenant,
) -> None:
    admin.execute("DELETE FROM app.deleted_checks")

    response = client.delete(f"/vendors/{ours.vendor_id}", headers=signed_in(auth, ours.user_id))

    assert response.status_code == 204
    assert tables_with_rows_of(admin, ours.organization_id) == KEPT_WITHOUT_VENDOR
    assert tables_with_rows_of(admin, theirs.organization_id) == every_table(admin) - {
        "deleted_checks"
    }
    assert set(storage.files) == {path_of(theirs)}
    assert threads(admin) == {str(theirs.check_run_id)}


def test_the_other_vendors_of_an_organization_stay(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer, ours: Tenant
) -> None:
    headers = signed_in(auth, ours.user_id)
    other = client.post(
        "/vendors", json={"name": "Other", "contact_email": "other@example.com"}, headers=headers
    ).json()["id"]
    before = tables_with_rows_of(admin, ours.organization_id)

    assert client.delete(f"/vendors/{other}", headers=headers).status_code == 204

    assert tables_with_rows_of(admin, ours.organization_id) == before
    [vendor] = client.get("/vendors", headers=headers).json()["vendors"]
    assert vendor["id"] == str(ours.vendor_id)


@pytest.mark.parametrize("target", ["theirs", "nobody's"])
def test_a_vendor_of_someone_else_cannot_be_deleted(
    admin: psycopg.Connection,
    client: TestClient,
    auth: AuthServer,
    storage: MemoryStorage,
    ours: Tenant,
    theirs: Tenant,
    target: str,
) -> None:
    vendor_id = theirs.vendor_id if target == "theirs" else uuid4()

    response = client.delete(f"/vendors/{vendor_id}", headers=signed_in(auth, ours.user_id))

    assert response.status_code == 404
    assert set(storage.files) == {path_of(ours), path_of(theirs)}
    assert tables_with_rows_of(admin, theirs.organization_id) == every_table(admin)


def test_a_vendor_with_a_corrected_certificate_is_deleted(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer, ours: Tenant
) -> None:
    """Its rows point at each other."""
    admin.execute(
        """
        WITH certificate AS (
          INSERT INTO app.certificates (organization_id, vendor_id, sample, sha256, supersedes_id)
          VALUES (%(organization)s, %(vendor)s, 'corrected', repeat('a', 64), %(certificate)s)
          RETURNING id
        )
        INSERT INTO app.check_runs
          (organization_id, certificate_id, requirement_set_id, as_of, previous_run_id)
        SELECT %(organization)s, id, %(requirements)s, '2026-12-01', %(run)s FROM certificate
        """,
        {
            "organization": ours.organization_id,
            "vendor": ours.vendor_id,
            "certificate": ours.certificate_id,
            "requirements": ours.requirement_set_id,
            "run": ours.check_run_id,
        },
    )

    response = client.delete(f"/vendors/{ours.vendor_id}", headers=signed_in(auth, ours.user_id))

    assert response.status_code == 204


def test_a_workspace_is_deleted_with_its_account(
    admin: psycopg.Connection,
    guest_accounts: None,
    client: TestClient,
    auth: AuthServer,
    storage: MemoryStorage,
    ours: Tenant,
    theirs: Tenant,
) -> None:
    for tenant in (ours, theirs):
        admin.execute("INSERT INTO auth.users VALUES (%s, false, now())", [tenant.user_id])

    response = client.delete("/organization", headers=signed_in(auth, ours.user_id))

    assert response.status_code == 204
    assert tables_with_rows_of(admin, ours.organization_id) == set()
    assert tables_with_rows_of(admin, theirs.organization_id) == every_table(admin)
    assert set(storage.files) == {path_of(theirs)}
    assert threads(admin) == {str(theirs.check_run_id)}
    assert admin.execute("SELECT id FROM auth.users").fetchall() == [(theirs.user_id,)]


def test_deleting_everything_again_works_too(
    guest_accounts: None, client: TestClient, auth: AuthServer, ours: Tenant
) -> None:
    """The first answer can get lost, and then the person tries again."""
    headers = signed_in(auth, ours.user_id)

    assert [client.delete("/organization", headers=headers).status_code for _ in range(2)] == [
        204,
        204,
    ]


def test_a_guest_cannot_delete_the_workspace(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer, ours: Tenant
) -> None:
    """A demo is deleted by itself."""
    headers = {"Authorization": f"Bearer {auth.token(ours.user_id, is_anonymous=True)}"}

    response = client.delete("/organization", headers=headers)

    assert response.status_code == 403
    assert response.json()["code"] == "not_for_guests"
    assert tables_with_rows_of(admin, ours.organization_id) == every_table(admin)


@pytest.mark.parametrize("what", ["vendor", "workspace"])
def test_if_a_file_cannot_be_deleted_trying_again_finishes(
    admin: psycopg.Connection,
    client: TestClient,
    auth: AuthServer,
    storage: MemoryStorage,
    ours: Tenant,
    what: str,
) -> None:
    add_file(admin, ours, storage)
    path = f"/vendors/{ours.vendor_id}" if what == "vendor" else "/organization"
    headers = signed_in(auth, ours.user_id)
    storage.broken = {"delete"}

    response = client.delete(path, headers=headers)

    assert response.status_code == 503
    assert tables_with_rows_of(admin, ours.organization_id) == every_table(admin)

    # One of the files was already deleted.
    storage.broken = set()
    storage.delete(path_of(ours))
    assert client.delete(path, headers=headers).status_code == 204
    assert storage.files == {}


@pytest.mark.parametrize("what", ["vendor", "workspace"])
def test_a_running_check_stops_the_deletion_before_any_file_is_deleted(
    admin: psycopg.Connection,
    client: TestClient,
    auth: AuthServer,
    storage: MemoryStorage,
    ours: Tenant,
    what: str,
) -> None:
    """Otherwise its worker would save progress for a check that no longer exists."""
    start_job(admin, ours, "1 minute")
    path = f"/vendors/{ours.vendor_id}" if what == "vendor" else "/organization"
    headers = signed_in(auth, ours.user_id)

    response = client.delete(path, headers=headers)

    assert response.status_code == 409
    assert response.json()["code"] == "check_running"
    assert set(storage.files) == {path_of(ours)}

    # A worker that stopped does not block it forever.
    admin.execute(
        "UPDATE app.jobs SET lease_expires_at = now() - interval '1 second'"
        " WHERE status = 'running'"
    )
    assert client.delete(path, headers=headers).status_code == 204


def test_another_vendors_running_check_does_not_matter(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer, ours: Tenant
) -> None:
    headers = signed_in(auth, ours.user_id)
    start_job(admin, ours, "1 minute")
    other = client.post(
        "/vendors", json={"name": "Other", "contact_email": "other@example.com"}, headers=headers
    ).json()["id"]

    assert client.delete(f"/vendors/{other}", headers=headers).status_code == 204


@pytest.mark.parametrize("what", ["vendor", "workspace"])
def test_a_file_uploaded_during_the_deletion_is_deleted_too(
    admin: psycopg.Connection,
    api_url: str,
    auth: AuthServer,
    ours: Tenant,
    what: str,
) -> None:
    class BusyStorage(MemoryStorage):
        def delete(self, path: str) -> None:
            super().delete(path)
            if path == path_of(ours):
                add_file(admin, ours, self)

    storage = BusyStorage()
    storage.files[path_of(ours)] = b"%PDF"
    path = f"/vendors/{ours.vendor_id}" if what == "vendor" else "/organization"

    with client_for(api_url, auth.url, storage) as client:
        response = client.delete(path, headers=signed_in(auth, ours.user_id))

    assert response.status_code == 204
    assert storage.files == {}


@pytest.mark.parametrize("what", ["vendor", "workspace"])
def test_a_check_that_starts_during_the_deletion_stops_it(
    admin: psycopg.Connection,
    api_url: str,
    worker_pool: ConnectionPool,
    ours: Tenant,
    what: str,
) -> None:
    add_job(admin, ours, add_run(admin, ours, as_of=IN_FORCE))
    files = [path_of(ours)]

    def delete() -> None:
        with create_pool(api_url, max_size=1) as pool, pool.connection() as connection:
            connection.execute(
                "SELECT set_config('app.organization_id', %s, true),"
                " set_config('app.user_id', %s, true)",
                [str(ours.organization_id), str(ours.user_id)],
            )
            if what == "vendor":
                connection.execute(DELETE_VENDOR, [ours.vendor_id, files])
            else:
                connection.execute(DELETE_WORKSPACE, [files])

    with ThreadPoolExecutor(1) as thread:
        with worker_pool.connection() as connection:
            assert claim_job(connection, "worker", timedelta(minutes=1))
            deletion = thread.submit(delete)
            wait_until(lambda: is_waiting_for_a_lock(admin))
        with pytest.raises(errors.ObjectInUse):
            deletion.result()

    assert "check_runs" in tables_with_rows_of(admin, ours.organization_id)


@pytest.mark.parametrize("what", ["vendor", "workspace"])
@pytest.mark.parametrize("job", ["waiting", "left by a stopped worker"])
def test_no_check_starts_once_files_are_being_deleted(
    admin: psycopg.Connection,
    api_url: str,
    auth: AuthServer,
    worker_pool: ConnectionPool,
    ours: Tenant,
    what: str,
    job: str,
) -> None:
    """It would stop the deletion halfway, with the files already gone."""
    claimed: list[ClaimedJob | None] = []

    class SlowStorage(MemoryStorage):
        def delete(self, path: str) -> None:
            super().delete(path)
            with worker_pool.connection() as connection:
                claimed.append(claim_job(connection, "worker", timedelta(minutes=1)))

    if job == "waiting":
        add_job(admin, ours, add_run(admin, ours, as_of=IN_FORCE))
    else:
        start_job(admin, ours, "-1 second")
    path = f"/vendors/{ours.vendor_id}" if what == "vendor" else "/organization"

    with client_for(api_url, auth.url, SlowStorage()) as client:
        response = client.delete(path, headers=signed_in(auth, ours.user_id))

    assert claimed == [None]
    assert response.status_code == 204


def is_waiting_for_a_lock(admin: psycopg.Connection) -> bool:
    return (
        admin.execute(
            """
            SELECT FROM pg_stat_activity
            WHERE query LIKE 'SELECT app.delete_%' AND wait_event_type = 'Lock'
            """
        ).rowcount
        > 0
    )


def test_deleting_a_vendor_does_not_give_back_todays_uploads(
    admin: psycopg.Connection,
    client: TestClient,
    auth: AuthServer,
    ours: Tenant,
) -> None:
    """Everyone shares one LLM quota."""
    headers = signed_in(auth, ours.user_id)
    pdf_headers = headers | {"Content-Type": "application/pdf"}

    def add_vendor() -> UUID:
        details = {"name": "New", "contact_email": "new@example.com"}
        return client.post("/vendors", json=details, headers=headers).json()["id"]

    def upload(vendor_id: UUID) -> int:
        path = f"/vendors/{vendor_id}/certificates?as_of=2027-03-01"
        return client.post(path, content=b"%PDF-1.7", headers=pdf_headers).status_code

    first = add_vendor()
    assert [upload(first) for _ in range(4)] == [201] * 4
    assert client.delete(f"/vendors/{first}", headers=headers).status_code == 204

    second = add_vendor()
    assert [upload(second) for _ in range(2)] == [201, 429]

    # Yesterday's do not count, and are forgotten.
    admin.execute("UPDATE app.deleted_checks SET started_at = started_at - interval '1 day'")
    assert upload(second) == 201
    assert client.delete(f"/vendors/{second}", headers=headers).status_code == 204
    assert admin.execute(
        "SELECT count(*) FROM app.deleted_checks WHERE organization_id = %s",
        [ours.organization_id],
    ).fetchone() == (2,)


def test_the_database_decides_whose_data_is_deleted(
    admin: psycopg.Connection, api_url: str, ours: Tenant, theirs: Tenant
) -> None:
    """Even if our own code passed the wrong vendor, or no user at all."""
    with create_pool(api_url, max_size=1) as pool:
        with (
            pytest.raises(errors.NoDataFound),
            organization_transaction(pool, ours.organization_id) as connection,
        ):
            connection.execute(DELETE_VENDOR, [theirs.vendor_id, [path_of(theirs)]])
        with (
            pytest.raises(errors.NoDataFound),
            organization_transaction(pool, ours.organization_id) as connection,
        ):
            connection.execute(DELETE_WORKSPACE, [[path_of(ours)]])

    for tenant in (ours, theirs):
        assert tables_with_rows_of(admin, tenant.organization_id) == every_table(admin)


def test_a_demo_is_not_deleted_as_a_workspace(
    admin: psycopg.Connection, client: TestClient, auth: AuthServer, ours: Tenant
) -> None:
    end(admin, ours.organization_id, "-1 hour")

    response = client.delete("/organization", headers=signed_in(auth, ours.user_id))

    assert response.status_code == 403
    assert tables_with_rows_of(admin, ours.organization_id) == every_table(admin)


@pytest.mark.parametrize(
    "call",
    [
        "app.delete_vendor(gen_random_uuid(), '{}')",
        "app.delete_workspace('{}')",
        "app.delete_organizations('{}')",
        "app.delete_account(gen_random_uuid())",
    ],
)
def test_only_the_api_may_delete_and_only_through_the_two_functions(
    api_url: str, worker_url: str, call: str
) -> None:
    both = [worker_url, api_url]
    urls = [worker_url] if call.startswith(("app.delete_vendor", "app.delete_workspace")) else both
    for url in urls:
        with (
            create_pool(url, max_size=1) as pool,
            pytest.raises(errors.InsufficientPrivilege),
            pool.connection() as connection,
        ):
            connection.execute(f"SELECT {call}".encode())
