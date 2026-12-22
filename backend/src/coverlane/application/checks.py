from dataclasses import dataclass
from datetime import date
from uuid import UUID, uuid4

import psycopg

from coverlane.application.audit import record_event
from coverlane.application.jobs import enqueue_job


class VendorNotFoundError(Exception):
    """The vendor does not exist in this organization."""


@dataclass(frozen=True)
class NewCheck:
    vendor_id: UUID
    storage_path: str
    sha256: str
    as_of: date
    actor: str


def start_check(connection: psycopg.Connection, organization_id: UUID, check: NewCheck) -> UUID:
    """Save a certificate and queue its check, in the caller's transaction."""
    certificate_id = uuid4()
    certificate = connection.execute(
        """
        INSERT INTO app.certificates (id, organization_id, vendor_id, storage_path, sha256)
        SELECT %s, organization_id, id, %s, %s FROM app.vendors
        WHERE organization_id = %s AND id = %s
        """,
        [certificate_id, check.storage_path, check.sha256, organization_id, check.vendor_id],
    )
    if certificate.rowcount == 0:
        raise VendorNotFoundError

    check_run_id = uuid4()
    connection.execute(
        """
        INSERT INTO app.check_runs (id, organization_id, certificate_id, as_of)
        VALUES (%s, %s, %s, %s)
        """,
        [check_run_id, organization_id, certificate_id, check.as_of],
    )
    enqueue_job(connection, organization_id, check_run_id)
    record_event(
        connection, organization_id, check_run_id, actor=check.actor, action="check_started"
    )
    return check_run_id
