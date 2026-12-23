from collections.abc import Iterator
from dataclasses import replace
from datetime import date
from uuid import uuid4

import psycopg
import pytest
from psycopg_pool import ConnectionPool
from tenants import Tenant, create_tenant

from coverlane.application.checks import (
    NewCheck,
    PreviousRunNotFoundError,
    RequirementsNotFoundError,
    VendorNotFoundError,
    start_check,
)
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


def test_a_corrected_certificate_is_linked_to_the_earlier_check(
    admin: psycopg.Connection, api_pool: ConnectionPool, tenant: Tenant, new_check: NewCheck
) -> None:
    corrected = replace(new_check, previous_run_id=tenant.check_run_id)

    with organization_transaction(api_pool, tenant.organization_id) as connection:
        check_run_id = start_check(connection, tenant.organization_id, corrected)

    links = admin.execute(
        """
        SELECT run.previous_run_id, certificate.supersedes_id
        FROM app.check_runs AS run
        JOIN app.certificates AS certificate ON certificate.id = run.certificate_id
        WHERE run.id = %s
        """,
        [check_run_id],
    ).fetchall()
    assert links == [(tenant.check_run_id, tenant.certificate_id)]


def test_an_earlier_check_must_be_for_the_same_vendor(
    admin: psycopg.Connection, api_pool: ConnectionPool, tenant: Tenant, new_check: NewCheck
) -> None:
    other_organization = create_tenant(admin, "Other")
    row = admin.execute(
        """
        INSERT INTO app.vendors (organization_id, name, contact_email)
        VALUES (%s, 'Example Paving', 'paving@example.com') RETURNING id
        """,
        [tenant.organization_id],
    ).fetchone()
    assert row is not None

    for corrected in (
        replace(new_check, previous_run_id=uuid4()),
        replace(new_check, previous_run_id=other_organization.check_run_id),
        replace(new_check, previous_run_id=tenant.check_run_id, vendor_id=row[0]),
    ):
        with (
            pytest.raises(PreviousRunNotFoundError),
            organization_transaction(api_pool, tenant.organization_id) as connection,
        ):
            start_check(connection, tenant.organization_id, corrected)

    assert saved_checks(admin) == []


def test_a_check_keeps_the_requirements_that_were_newest_when_it_started(
    admin: psycopg.Connection, api_pool: ConnectionPool, tenant: Tenant, new_check: NewCheck
) -> None:
    create_tenant(admin, "Other")

    def start() -> object:
        with organization_transaction(api_pool, tenant.organization_id) as connection:
            return start_check(connection, tenant.organization_id, new_check)

    before = start()
    admin.execute(
        """
        INSERT INTO app.requirement_sets
          (organization_id, version, general_liability_each_occurrence, general_liability_aggregate,
           auto_liability, additional_insured)
        VALUES (%s, 2, 9, 9, 9, false)
        """,
        [tenant.organization_id],
    )
    after = start()

    versions = admin.execute(
        """
        SELECT run.id, requirements.version FROM app.check_runs AS run
        JOIN app.requirement_sets AS requirements ON requirements.id = run.requirement_set_id
        WHERE run.id = ANY(%s)
        """,
        [[before, after]],
    ).fetchall()
    assert dict(versions) == {before: 1, after: 2}


def test_a_check_without_requirements_is_rejected(
    admin: psycopg.Connection, api_pool: ConnectionPool, new_check: NewCheck
) -> None:
    row = admin.execute(
        """
        WITH organization AS (
          INSERT INTO app.organizations (name) VALUES ('New') RETURNING id
        )
        INSERT INTO app.vendors (organization_id, name, contact_email)
        SELECT id, 'Vendor', 'office@example.com' FROM organization RETURNING organization_id, id
        """
    ).fetchone()
    assert row is not None
    organization_id, vendor_id = row

    with (
        pytest.raises(RequirementsNotFoundError),
        organization_transaction(api_pool, organization_id) as connection,
    ):
        start_check(connection, organization_id, replace(new_check, vendor_id=vendor_id))

    assert saved_checks(admin) == []
