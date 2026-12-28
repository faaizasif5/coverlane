"""Deletes a vendor or a workspace for good. See docs/adr/0035-clients-control-their-data.md."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

import psycopg

from coverlane.application.members import NoWorkspaceError
from coverlane.application.storage import Storage
from coverlane.application.vendors import VendorNotFoundError

# Someone can keep uploading, but only a few files a day.
_ROUNDS = 5
_FILES_AT_ONCE = 8


class CheckRunningError(Exception):
    """A worker is reading a certificate that should be deleted."""


def delete_vendor(
    connection: psycopg.Connection, vendor_id: UUID, deleted_files: list[str]
) -> list[str]:
    """Delete a vendor of the transaction's organization, or return the files to delete first."""
    try:
        [(files,)] = connection.execute(
            "SELECT app.delete_vendor(%s, %s)", [vendor_id, deleted_files]
        ).fetchall()
    except psycopg.errors.NoDataFound:
        raise VendorNotFoundError from None
    except psycopg.errors.ObjectInUse:
        raise CheckRunningError from None
    return files


def delete_workspace(connection: psycopg.Connection, deleted_files: list[str]) -> list[str]:
    """Delete all that the transaction's user has, or return the files to delete first."""
    try:
        [(files,)] = connection.execute(
            "SELECT app.delete_workspace(%s)", [deleted_files]
        ).fetchall()
    except psycopg.errors.NoDataFound:
        raise NoWorkspaceError from None
    except psycopg.errors.ObjectInUse:
        raise CheckRunningError from None
    return files


def delete_with_files(delete: Callable[[list[str]], list[str]], storage: Storage) -> None:
    """Delete the files, and then what they belong to. Safe to repeat after a failure.

    `delete` runs one of the functions above in its own transaction, so that no lock is held while
    storage answers.
    """
    deleted: list[str] = []
    for _ in range(_ROUNDS):
        try:
            files = delete(deleted)
        except psycopg.errors.DeadlockDetected:
            # Someone decides on one of its emails right now, and Postgres stopped us.
            continue
        if not files:
            return
        with ThreadPoolExecutor(_FILES_AT_ONCE) as threads:
            # Waits for each file, and raises if one could not be deleted.
            list(threads.map(storage.delete, files))
        deleted += files
    raise CheckRunningError
