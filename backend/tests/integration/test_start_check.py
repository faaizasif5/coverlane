from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from uuid import uuid4

import psycopg
import pytest
from psycopg_pool import ConnectionPool
from tenants import Tenant, create_tenant

from coverlane.application.checks import NewCheck, VendorNotFoundError, start_check
from coverlane.infrastructure.database import create_pool, organization_transaction


@pytest.fixture
def api_pool(api_url: str) -> Iterator[ConnectionPool]:
    with create_pool(api_url, max_size=1) as pool:
        yield pool


@pytest.fixture
def new_check(tenant: Tenant) -> NewCheck:
    return NewCheck(
        vendor_id=tenant.vendor_id,
        storage_path="samples/two.pdf",
        sha256="b" * 64,
        as_of=date(2027, 1, 15),
        actor="user-1",
    )


def saved_checks(admin: psycopg.Connection) -> list[tuple[object, ...]]:
    return admin.execute(
        """
        SELECT run.organization_id, run.id, run.status, run.as_of, certificate.vendor_id,
               certificate.storage_path, job.status, event.actor, event.action
        FROM app.certificates AS certificate
        LEFT JOIN app.check_runs AS run ON run.certificate_id = certificate.id
        LEFT JOIN app.jobs AS job ON job.check_run_id = run.id
        LEFT JOIN app.audit_events AS event ON event.check_run_id = run.id
        WHERE certificate.storage_path = 'samples/two.pdf'
        """
    ).fetchall()


def test_the_certificate_run_job_and_audit_event_are_saved_together(
    admin: psycopg.Connection, api_pool: ConnectionPool, tenant: Tenant, new_check: NewCheck
) -> None:
    with organization_transaction(api_pool, tenant.organization_id) as connection:
        check_run_id = start_check(connection, tenant.organization_id, new_check)

    assert saved_checks(admin) == [
        (
            tenant.organization_id,
            check_run_id,
            "queued",
            date(2027, 1, 15),
            tenant.vendor_id,
            "samples/two.pdf",
            "queued",
            "user-1",
            "check_started",
        )
    ]


def test_nothing_is_saved_if_the_job_cannot_be_queued(
    admin: psycopg.Connection, api_pool: ConnectionPool, tenant: Tenant, new_check: NewCheck
) -> None:
    admin.execute("ALTER TABLE app.jobs ADD CONSTRAINT reject_new CHECK (false) NOT VALID")
    try:
        with (
            pytest.raises(psycopg.errors.CheckViolation),
            organization_transaction(api_pool, tenant.organization_id) as connection,
        ):
            start_check(connection, tenant.organization_id, new_check)
    finally:
        admin.execute("ALTER TABLE app.jobs DROP CONSTRAINT reject_new")

    assert saved_checks(admin) == []


def test_an_unknown_vendor_is_rejected(
    admin: psycopg.Connection, api_pool: ConnectionPool, tenant: Tenant, new_check: NewCheck
) -> None:
    other = create_tenant(admin, "Other")

    for vendor_id in (uuid4(), other.vendor_id):
        with (
            pytest.raises(VendorNotFoundError),
            organization_transaction(api_pool, tenant.organization_id) as connection,
        ):
            start_check(connection, tenant.organization_id, replace(new_check, vendor_id=vendor_id))

    assert saved_checks(admin) == []
