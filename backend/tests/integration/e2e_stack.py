"""The API and worker for the browser test, which `pnpm e2e` runs.

Usage: python e2e_stack.py prepare | api | worker | clean

They differ from the real ones in four ways: their own database, recorded LLM replies, a fixed
date, because the policies on the sample certificates expire, and one file with values that nothing
confirms, because the samples have none and no picture is sent to a model here.
"""

import hashlib
import os
import sys
from dataclasses import replace
from datetime import date
from functools import partial
from threading import Event

import psycopg
import uvicorn
from databases import ADMIN_URL, create_database, drop_database, log_in_as, url_of
from pydantic import SecretStr
from recorded import CERTIFICATES, RecordedLlm

from coverlane.api.app import build_app
from coverlane.api.caller import current_date
from coverlane.application.fields import CertificateFile, CertificateReader
from coverlane.domain.certificate import ExtractedField, FieldName, FieldStatus
from coverlane.infrastructure.database import create_pool
from coverlane.infrastructure.pdf_process import read_pdf_safely
from coverlane.infrastructure.supabase_storage import SupabaseStorage
from coverlane.settings import ApiSettings, StorageSettings
from coverlane.worker.handler import run_check
from coverlane.worker.runner import Worker

DATABASE = "coverlane_e2e"
TODAY = date(2027, 1, 15)
PORT = 8100
# The browser test adds the same comment to the end of the file.
UNSURE_FILE = hashlib.sha256(
    (CERTIFICATES / "complete_table.pdf").read_bytes() + b"\n%unsure\n"
).hexdigest()


class UnsureReader(CertificateReader):
    """Reads one file as if nothing confirmed two of its values, one of them without a place."""

    def read(self, file: CertificateFile) -> dict[FieldName, ExtractedField]:
        fields = super().read(file)
        if file.sha256 == UNSURE_FILE:
            auto, umbrella = (
                FieldName.AUTO_LIABILITY_POLICY_NUMBER,
                FieldName.UMBRELLA_POLICY_NUMBER,
            )
            unsure = FieldStatus.UNCONFIRMED
            fields[auto] = replace(fields[auto], status=unsure, evidence=None)
            fields[umbrella] = replace(fields[umbrella], status=unsure)
        return fields


def prepare() -> None:
    create_database(DATABASE)


def serve_api() -> None:
    settings = _storage_settings()
    app = build_app(
        ApiSettings(
            api_database_url=SecretStr(log_in_as(url_of(DATABASE), "coverlane_api:local-api")),
            supabase_url=settings.supabase_url,
            supabase_secret_key=settings.supabase_secret_key,
            demo_enabled=True,
        )
    )
    app.dependency_overrides[current_date] = lambda: TODAY
    uvicorn.run(app, port=PORT, log_config=None)


def work() -> None:
    llm = RecordedLlm()
    url = log_in_as(url_of(DATABASE), "coverlane_worker:local-worker")
    with _storage() as storage, create_pool(url, max_size=3) as pool:
        reader = UnsureReader(storage, read_pdf_safely, llm)
        Worker(pool, partial(run_check, reader, llm), poll_interval_seconds=0.2).run(Event())


def clean() -> None:
    """Remove the files this database knows of, the database, and the accounts of the test."""
    with psycopg.connect(url_of(DATABASE)) as connection, _storage() as storage:
        paths = connection.execute(
            "SELECT storage_path FROM app.certificates WHERE storage_path IS NOT NULL"
        ).fetchall()
        for (path,) in paths:
            storage.delete(path)
        users = connection.execute("SELECT user_id FROM app.organization_members").fetchall()
    drop_database(DATABASE)
    with psycopg.connect(ADMIN_URL) as connection:
        connection.execute(
            "DELETE FROM auth.users WHERE email = %s OR id = ANY(%s)",
            [os.environ["E2E_EMAIL"], [user_id for (user_id,) in users]],
        )


def _storage_settings() -> StorageSettings:
    return StorageSettings()  # pyright: ignore[reportCallIssue]


def _storage() -> SupabaseStorage:
    settings = _storage_settings()
    return SupabaseStorage(settings.supabase_url, settings.supabase_secret_key.get_secret_value())


if __name__ == "__main__":
    {"prepare": prepare, "api": serve_api, "worker": work, "clean": clean}[sys.argv[1]]()
