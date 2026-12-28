"""The API and worker for the browser test, which `pnpm e2e` runs.

Usage: python e2e_stack.py prepare | api | worker | clean | sample CHECK_ID | waiting CHECK_ID

They differ from the real ones in four ways: their own database, recorded LLM replies, a fixed
date, because the policies on the sample certificates expire, and two files that a picture would
leave to a person, because no picture is sent to a model here.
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
from coverlane.domain.certificate import (
    ExtractedField,
    FieldName,
    FieldStatus,
    Reading,
    Remarks,
)
from coverlane.infrastructure.database import create_pool
from coverlane.infrastructure.pdf_process import read_pdf_safely
from coverlane.infrastructure.supabase_storage import SupabaseStorage
from coverlane.settings import ApiSettings, StorageSettings
from coverlane.worker.handler import run_check
from coverlane.worker.runner import Worker

DATABASE = "coverlane_e2e"
TODAY = date(2027, 1, 15)
PORT = 8100


def _with_comment(comment: bytes) -> str:
    """The browser test adds the same comment to the end of the file."""
    data = (CERTIFICATES / "complete_table.pdf").read_bytes()
    return hashlib.sha256(data + b"\n%" + comment + b"\n").hexdigest()


UNSURE_FILE, REMARKED_FILE = _with_comment(b"unsure"), _with_comment(b"remarked")


class UnsureReader(CertificateReader):
    """Reads one file as if nothing confirmed five of its values, one of them without a place.

    Another one, as if a remark could change the auto policy's dates or be about an umbrella.
    """

    def read(self, file: CertificateFile) -> Reading:
        reading = super().read(file)
        fields = reading.fields
        if file.sha256 == REMARKED_FILE:
            dates = {FieldName.AUTO_LIABILITY_EFFECTIVE_DATE, FieldName.AUTO_LIABILITY_EXPIRY_DATE}
            umbrella = {name for name in FieldName if name.startswith("umbrella_")}
            for name in dates:
                fields[name] = replace(fields[name], status=FieldStatus.UNCONFIRMED)
            for name in umbrella:
                fields[name] = ExtractedField(FieldStatus.UNCLEAR)
            place = fields[FieldName.CERTIFICATE_HOLDER].evidence
            assert place
            remark = replace(place, quote="Event on 10/03/2026 through 10/11/2026")
            return Reading(
                fields, Remarks((remark,), frozenset(dates | umbrella)), without_picture=True
            )
        if file.sha256 == UNSURE_FILE:
            auto, umbrella = (
                FieldName.AUTO_LIABILITY_POLICY_NUMBER,
                FieldName.UMBRELLA_POLICY_NUMBER,
            )
            unsure = FieldStatus.UNCONFIRMED
            fields[auto] = replace(fields[auto], status=unsure, evidence=None)
            names = (FieldName.INSURED_NAME, FieldName.CERTIFICATE_HOLDER)
            for name in (umbrella, FieldName.UMBRELLA_LIMIT, *names):
                fields[name] = replace(fields[name], status=unsure)
        return reading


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


def turn_into_sample() -> None:
    """Let a check be one of a sample, as accounts still have from when they could start some."""
    with psycopg.connect(url_of(DATABASE)) as connection, _storage() as storage:
        certificate = connection.execute(
            """
            SELECT id, storage_path FROM app.certificates
            WHERE id = (SELECT certificate_id FROM app.check_runs WHERE id = %s)
            """,
            [sys.argv[2]],
        ).fetchone()
        assert certificate
        connection.execute(
            "UPDATE app.certificates SET sample = 'expired', storage_path = NULL WHERE id = %s",
            [certificate[0]],
        )
        storage.delete(certificate[1])


def let_wait() -> None:
    """Let a finished check wait for approval, as accounts' checks did before ADR 39."""
    with psycopg.connect(url_of(DATABASE)) as connection:
        connection.execute(
            "UPDATE app.check_runs SET status = 'awaiting_approval' WHERE id = %s", [sys.argv[2]]
        )


def use_up_uploads() -> None:
    """Let whoever started a check have started ten more today."""
    with psycopg.connect(url_of(DATABASE)) as connection:
        connection.execute(
            """
            INSERT INTO app.audit_events (organization_id, check_run_id, actor, action)
            SELECT organization_id, check_run_id, actor, 'check_started'
            FROM app.audit_events, generate_series(1, 10)
            WHERE check_run_id = %s AND action = 'check_started'
            """,
            [sys.argv[2]],
        )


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
    commands = {
        "prepare": prepare,
        "api": serve_api,
        "worker": work,
        "clean": clean,
        "sample": turn_into_sample,
        "waiting": let_wait,
        "used-up": use_up_uploads,
    }
    commands[sys.argv[1]]()
