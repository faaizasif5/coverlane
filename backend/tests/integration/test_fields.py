"""Reading a certificate, and waiting until a person confirms what it says."""

# reportlab leaves some of its own types incomplete.
# pyright: reportUnknownMemberType=false

import hashlib
import json
import sys
from collections.abc import Callable, Iterator, Mapping, Set
from dataclasses import replace
from datetime import date, timedelta
from functools import partial
from pathlib import Path
from typing import LiteralString, cast
from uuid import UUID

import psycopg
import pytest
import recorded
from crashes import CrashError
from folder_storage import FolderStorage
from processes import REAL_WORKER, TEST_WORKER, kill_worker_after, process, wait_until
from psycopg.sql import SQL
from psycopg_pool import ConnectionPool
from recorded import CERTIFICATES, RecordedLlm, run_check
from reportlab.pdfgen.canvas import Canvas
from runs import IN_FORCE, add_job, add_run, events, job_statuses, outcomes, read, run_status
from tenants import Tenant, create_tenant

from coverlane.application.fields import (
    CertificateFile,
    CertificateReader,
    InvalidFieldsError,
    NotAwaitingConfirmationError,
    confirm_fields,
    save_fields,
)
from coverlane.application.jobs import (
    MAX_ATTEMPTS,
    ClaimedJob,
    LeaseLostError,
    claim_job,
    complete_job,
)
from coverlane.application.llm import LlmError, LlmProblem, LlmReply, LlmRequest
from coverlane.application.picture import PictureReader
from coverlane.application.samples import Sample, sample_pdf
from coverlane.domain.certificate import (
    Evidence,
    ExtractedField,
    FieldName,
    FieldStatus,
    FieldValue,
    Reading,
    Remarks,
    value_from_text,
)
from coverlane.domain.document import Box
from coverlane.domain.rules import Rule
from coverlane.infrastructure.database import create_pool, organization_transaction
from coverlane.infrastructure.pdf_process import draw_page_safely, read_pdf_safely
from coverlane.logging import configure_logging
from coverlane.worker import handler
from coverlane.worker.runner import Worker
from coverlane.workflow import graph
from tests.scans import boxes, changed, scan
from tests.storage_server import SECRET_KEY, storage_server

Values = Mapping[FieldName, FieldValue | None]
Fields = dict[FieldName, ExtractedField]
EXPIRY = FieldName.GENERAL_LIABILITY_EXPIRY_DATE
WITHOUT_PICTURE = """
    SELECT actor FROM app.audit_events
    WHERE organization_id = %s AND action = 'read_without_picture'
"""
UNTIL_CONFIRMATION = ["fields_extracted", "confirmation_requested"]


@pytest.fixture
def api_pool(api_url: str) -> Iterator[ConnectionPool]:
    with create_pool(api_url, max_size=2) as pool:
        yield pool


def use_certificate(admin: psycopg.Connection, tenant: Tenant, path: Path) -> None:
    admin.execute(
        "UPDATE app.certificates SET storage_path = %s, sha256 = %s WHERE id = %s",
        [path.name, hashlib.sha256(path.read_bytes()).hexdigest(), tenant.certificate_id],
    )


@pytest.fixture
def run_id(admin: psycopg.Connection, tenant: Tenant) -> UUID:
    """A queued run whose certificate nobody has read yet."""
    use_certificate(admin, tenant, CERTIFICATES / "complete_table.pdf")
    run_id = add_run(admin, tenant, as_of=IN_FORCE, confirmed=False)
    add_job(admin, tenant, run_id)
    return run_id


def extracted(admin: psycopg.Connection, run_id: UUID) -> dict[FieldName, FieldValue | None]:
    rows = admin.execute(
        "SELECT name, value FROM app.extracted_fields WHERE check_run_id = %s", [run_id]
    ).fetchall()
    return {
        FieldName(name): None if value is None else value_from_text(FieldName(name), value)
        for name, value in rows
    }


def confirm(
    pool: ConnectionPool,
    tenant: Tenant,
    run_id: UUID,
    values: Values,
    compared: Set[FieldName] = frozenset(),
    *,
    remarks_change_nothing: bool = False,
) -> None:
    with organization_transaction(pool, tenant.organization_id) as connection:
        confirm_fields(
            connection,
            tenant.organization_id,
            run_id,
            values,
            compared=compared,
            remarks_change_nothing=remarks_change_nothing,
            actor="Sam",
        )


def failure_reason(admin: psycopg.Connection, run_id: UUID) -> object:
    return read(admin, "SELECT failure_reason FROM app.check_runs WHERE id = %s", run_id)[0]


def confirmations(admin: psycopg.Connection, run_id: UUID) -> list[object]:
    return read(
        admin, "SELECT confirmed_by FROM app.field_confirmations WHERE check_run_id = %s", run_id
    )


def test_a_certificate_is_read_and_waits_for_a_person(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID
) -> None:
    Worker(worker_pool, run_check).run_next_job()

    assert run_status(admin, run_id) == "awaiting_confirmation"
    assert job_statuses(admin, run_id) == ["completed"]
    fields = extracted(admin, run_id)
    assert set(fields) == set(FieldName)
    assert fields[EXPIRY] == date(2027, 6, 30)
    assert fields[FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT] == 1_000_000
    evidence = admin.execute(
        """
        SELECT quote, page, box_left < box_right, box_top < box_bottom FROM app.extracted_fields
        WHERE check_run_id = %s AND name = %s
        """,
        [run_id, EXPIRY],
    ).fetchone()
    assert evidence == ("06/30/2027", 1, True, True)
    assert outcomes(admin, run_id) == []
    assert events(admin, run_id) == UNTIL_CONFIRMATION


def test_the_rule_uses_what_the_person_confirmed(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_pool: ConnectionPool,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    worker = Worker(worker_pool, run_check)
    worker.run_next_job()
    values = extracted(admin, run_id) | {EXPIRY: date(2026, 12, 31)}

    confirm(api_pool, tenant, run_id, values)
    worker.run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert read(
        admin,
        "SELECT reason FROM app.findings WHERE check_run_id = %s AND outcome = 'issue'",
        run_id,
    ) == ["General liability expired on 2026-12-31."]
    assert extracted(admin, run_id)[EXPIRY] == date(2027, 6, 30)
    assert events(admin, run_id) == [
        *UNTIL_CONFIRMATION,
        "fields_corrected",
        "certificate_evaluated",
        "email_drafted",
        "check_completed",
    ]


def test_unchanged_fields_are_confirmed_not_corrected(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_pool: ConnectionPool,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    worker = Worker(worker_pool, run_check)
    worker.run_next_job()

    confirm(api_pool, tenant, run_id, extracted(admin, run_id))
    worker.run_next_job()

    assert run_status(admin, run_id) == "completed"
    assert outcomes(admin, run_id) == ["pass"] * len(Rule)
    assert confirmations(admin, run_id) == ["Sam"]
    assert events(admin, run_id) == [
        *UNTIL_CONFIRMATION,
        "fields_confirmed",
        "certificate_evaluated",
        "check_completed",
    ]


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({EXPIRY: "2027-06-30"}, id="date as text"),
        pytest.param({FieldName.UMBRELLA_LIMIT: True}, id="answer as limit"),
        pytest.param({FieldName.UMBRELLA_LIMIT: -1}, id="negative limit"),
        pytest.param({FieldName.INSURED_NAME: "  "}, id="blank name"),
        pytest.param({FieldName.INSURED_NAME: "Ac\0me"}, id="character Postgres refuses"),
        pytest.param(None, id="missing field"),
    ],
)
def test_an_invalid_confirmation_saves_nothing(
    admin: psycopg.Connection,
    api_pool: ConnectionPool,
    tenant: Tenant,
    change: Values | None,
) -> None:
    run_id = add_run(admin, tenant, as_of=IN_FORCE, status="awaiting_confirmation", confirmed=False)
    values: Values = {} if change is None else {**dict.fromkeys(FieldName), **change}

    with pytest.raises(InvalidFieldsError):
        confirm(api_pool, tenant, run_id, values)

    assert run_status(admin, run_id) == "awaiting_confirmation"
    assert confirmations(admin, run_id) == job_statuses(admin, run_id) == []


@pytest.mark.parametrize("status", ["queued", "awaiting_approval", "completed", "failed"])
def test_a_run_that_is_not_waiting_cannot_be_confirmed(
    admin: psycopg.Connection, api_pool: ConnectionPool, tenant: Tenant, status: str
) -> None:
    run_id = add_run(admin, tenant, as_of=IN_FORCE, status=status, confirmed=False)

    with pytest.raises(NotAwaitingConfirmationError):
        confirm(api_pool, tenant, run_id, dict.fromkeys(FieldName))

    assert run_status(admin, run_id) == status
    assert confirmations(admin, run_id) == []


def test_fields_are_confirmed_once_and_only_by_their_organization(
    admin: psycopg.Connection, api_pool: ConnectionPool, tenant: Tenant
) -> None:
    run_id = add_run(admin, tenant, as_of=IN_FORCE, status="awaiting_confirmation", confirmed=False)
    nothing: Values = dict.fromkeys(FieldName)

    with pytest.raises(NotAwaitingConfirmationError):
        confirm(api_pool, create_tenant(admin, "Theirs"), run_id, nothing)
    confirm(api_pool, tenant, run_id, nothing)
    with pytest.raises(NotAwaitingConfirmationError):
        confirm(api_pool, tenant, run_id, nothing)

    assert confirmations(admin, run_id) == ["Sam"]
    assert job_statuses(admin, run_id) == ["queued"]


# The first save only looks for fields. The second saves them.
@pytest.mark.parametrize(("saves", "fields"), [(1, 0), (2, len(FieldName))])
def test_a_worker_killed_while_reading_is_replaced(
    admin: psycopg.Connection, worker_url: str, run_id: UUID, saves: int, fields: int
) -> None:
    kill_worker_after(saves, worker_url)
    assert run_status(admin, run_id) == "queued"
    assert len(extracted(admin, run_id)) == fields

    with process([*TEST_WORKER, worker_url]):
        wait_until(lambda: run_status(admin, run_id) == "awaiting_confirmation")

    assert len(extracted(admin, run_id)) == len(FieldName)
    assert events(admin, run_id) == UNTIL_CONFIRMATION


def test_a_worker_killed_after_confirmation_is_replaced(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    worker_url: str,
    api_pool: ConnectionPool,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    Worker(worker_pool, run_check).run_next_job()
    confirm(api_pool, tenant, run_id, extracted(admin, run_id))

    kill_worker_after(1, worker_url)
    assert run_status(admin, run_id) == "queued"
    with process([*TEST_WORKER, worker_url]):
        wait_until(lambda: run_status(admin, run_id) == "completed")

    assert outcomes(admin, run_id) == ["pass"] * len(Rule)
    assert confirmations(admin, run_id) == ["Sam"]


@pytest.mark.parametrize(("saves_first", "calls"), [(False, 2), (True, 1)])
def test_a_crash_calls_the_llm_again_only_if_its_fields_were_not_saved(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    run_id: UUID,
    monkeypatch: pytest.MonkeyPatch,
    saves_first: bool,
    calls: int,
) -> None:
    llm = RecordedLlm()
    worker = Worker(worker_pool, partial(handler.run_check, replace(recorded.reader, llm=llm), llm))

    def crash(connection: psycopg.Connection, job: ClaimedJob, reading: Reading) -> None:
        if saves_first:
            save_fields(connection, job, reading)
            connection.commit()
        raise CrashError

    with monkeypatch.context() as patch:
        patch.setattr(graph, "save_fields", crash)
        with pytest.raises(CrashError):
            worker.run_next_job()
    admin.execute("UPDATE app.jobs SET lease_expires_at = now() WHERE status = 'running'")
    worker.run_next_job()

    assert run_status(admin, run_id) == "awaiting_confirmation"
    assert llm.calls == calls
    assert events(admin, run_id) == UNTIL_CONFIRMATION


def test_a_stale_worker_cannot_save_fields_and_a_late_one_changes_none(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID
) -> None:
    with worker_pool.connection() as connection:
        job = claim_job(connection, "worker", timedelta(minutes=1))
    assert job is not None
    missing = Reading(dict.fromkeys(FieldName, ExtractedField(FieldStatus.MISSING)))
    unclear = Reading(dict.fromkeys(FieldName, ExtractedField(FieldStatus.UNCLEAR)), REMARKS)
    for reading in (missing, unclear):
        with organization_transaction(worker_pool, job.organization_id) as connection:
            save_fields(connection, job, reading)
    statuses = "SELECT DISTINCT status FROM app.extracted_fields WHERE check_run_id = %s"
    assert read(admin, statuses, run_id) == ["missing"]
    assert saved_remarks(admin, run_id) is None

    admin.execute("UPDATE app.jobs SET lease_token = gen_random_uuid() WHERE id = %s", [job.id])
    with (
        pytest.raises(LeaseLostError),
        organization_transaction(worker_pool, job.organization_id) as connection,
    ):
        save_fields(connection, job, missing)


UNSURE = ExtractedField(FieldStatus.UNCONFIRMED, date(2027, 6, 30))
REMARKS = Remarks(
    (
        Evidence(1, Box(40, 540.5, 192, 548), "Event on 10/03/2026"),
        Evidence(2, Box(1, 2, 3, 4), "“Ends” 10/11/2026"),
    ),
    frozenset({EXPIRY}),
)


def saved_remarks(admin: psycopg.Connection, run_id: UUID) -> object:
    return read(admin, "SELECT remarks FROM app.check_runs WHERE id = %s", run_id)[0]


def save(
    pool: ConnectionPool,
    admin: psycopg.Connection,
    run_id: UUID,
    stated: Fields,
    remarks: Remarks | None = None,
) -> None:
    """Save a certificate that states only these fields, and wait for a person."""
    with pool.connection() as connection:
        job = claim_job(connection, "worker", timedelta(minutes=1))
    assert job is not None
    fields = dict.fromkeys(FieldName, ExtractedField(FieldStatus.MISSING)) | stated
    with organization_transaction(pool, job.organization_id) as connection:
        save_fields(connection, job, Reading(fields, remarks))
        complete_job(connection, job)
    admin.execute(
        "UPDATE app.check_runs SET status = 'awaiting_confirmation' WHERE id = %s", [run_id]
    )


@pytest.mark.parametrize(
    "evidence", [None, Evidence(1, Box(1, 2, 3, 4), "06/30/2O27")], ids=["no place", "a place"]
)
def test_an_unconfirmed_value_is_saved_with_or_without_its_place(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID, evidence: Evidence | None
) -> None:
    save(worker_pool, admin, run_id, {EXPIRY: replace(UNSURE, evidence=evidence)})

    row = admin.execute(
        """
        SELECT status, value, quote, page, box_bottom FROM app.extracted_fields
        WHERE check_run_id = %s AND name = %s
        """,
        [run_id, EXPIRY],
    ).fetchone()
    place = (None, None, None) if evidence is None else ("06/30/2O27", 1, 4)
    assert row == ("unconfirmed", "2027-06-30", *place)


@pytest.mark.parametrize(
    "change",
    [
        pytest.param("value = NULL", id="without a value"),
        pytest.param("page = 1", id="with a part of its place"),
        pytest.param("status = 'found'", id="found, but without a place"),
        pytest.param("status = 'unclear'", id="unclear, but with a value"),
    ],
)
def test_the_database_refuses_a_value_that_does_not_fit_its_status(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID, change: LiteralString
) -> None:
    save(worker_pool, admin, run_id, {EXPIRY: UNSURE})

    with pytest.raises(psycopg.errors.CheckViolation):
        admin.execute(
            SQL("UPDATE app.extracted_fields SET {} WHERE check_run_id = %s AND name = %s").format(
                SQL(change)
            ),
            [run_id, EXPIRY],
        )


def test_an_unconfirmed_value_is_not_accepted_until_a_person_compared_it(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_pool: ConnectionPool,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    save(worker_pool, admin, run_id, {EXPIRY: UNSURE})
    values = extracted(admin, run_id)

    for compared in (set[FieldName](), {FieldName.UMBRELLA_LIMIT}):
        with pytest.raises(InvalidFieldsError):
            confirm(api_pool, tenant, run_id, values, compared)
        assert run_status(admin, run_id) == "awaiting_confirmation"
        assert confirmations(admin, run_id) == []

    confirm(api_pool, tenant, run_id, values, {EXPIRY})
    assert confirmations(admin, run_id) == ["Sam"]
    assert events(admin, run_id)[-1] == "fields_confirmed"


def test_one_answer_about_the_remarks_settles_what_waits_only_for_them(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_pool: ConnectionPool,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    save(worker_pool, admin, run_id, {EXPIRY: UNSURE}, REMARKS)
    values = extracted(admin, run_id)

    with pytest.raises(InvalidFieldsError):
        confirm(api_pool, tenant, run_id, values)
    assert run_status(admin, run_id) == "awaiting_confirmation"

    confirm(api_pool, tenant, run_id, values, remarks_change_nothing=True)
    assert confirmations(admin, run_id) == ["Sam"]
    # So it can be seen later that a person decided it.
    assert events(admin, run_id)[-2:] == ["remarks_set_aside", "fields_confirmed"]


def test_remarks_that_can_change_something_leave_each_value_to_the_person(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_pool: ConnectionPool,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    save(worker_pool, admin, run_id, {EXPIRY: UNSURE}, REMARKS)

    confirm(api_pool, tenant, run_id, extracted(admin, run_id), {EXPIRY})

    assert "remarks_set_aside" not in events(admin, run_id)


def test_the_answer_about_the_remarks_does_not_cover_a_field_with_another_doubt(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_pool: ConnectionPool,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    other = FieldName.AUTO_LIABILITY_EXPIRY_DATE
    save(worker_pool, admin, run_id, {EXPIRY: UNSURE, other: UNSURE}, REMARKS)
    values = extracted(admin, run_id)

    with pytest.raises(InvalidFieldsError):
        confirm(api_pool, tenant, run_id, values, remarks_change_nothing=True)
    # Nothing is saved, not even the answer.
    assert "remarks_set_aside" not in events(admin, run_id)

    confirm(api_pool, tenant, run_id, values, {other}, remarks_change_nothing=True)
    assert confirmations(admin, run_id) == ["Sam"]


def test_nobody_can_set_remarks_aside_that_the_certificate_does_not_have(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_pool: ConnectionPool,
    tenant: Tenant,
    run_id: UUID,
) -> None:
    save(worker_pool, admin, run_id, {EXPIRY: UNSURE})
    values = extracted(admin, run_id)

    with pytest.raises(InvalidFieldsError):
        confirm(api_pool, tenant, run_id, values, {EXPIRY}, remarks_change_nothing=True)

    assert run_status(admin, run_id) == "awaiting_confirmation"


def test_a_value_is_saved_without_spaces_around_it(
    admin: psycopg.Connection, worker_pool: ConnectionPool, run_id: UUID
) -> None:
    """The web app and the API trim what a person sends, so it would look changed."""
    number = FieldName.UMBRELLA_POLICY_NUMBER
    save(worker_pool, admin, run_id, {number: ExtractedField(FieldStatus.UNCONFIRMED, " UM 1 \n")})

    assert extracted(admin, run_id)[number] == "UM 1"


@pytest.mark.parametrize("answer", [date(2027, 6, 29), None])
def test_an_unconfirmed_value_can_be_changed_or_removed_instead(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    api_pool: ConnectionPool,
    tenant: Tenant,
    run_id: UUID,
    answer: date | None,
) -> None:
    save(worker_pool, admin, run_id, {EXPIRY: UNSURE})

    confirm(api_pool, tenant, run_id, extracted(admin, run_id) | {EXPIRY: answer})

    assert events(admin, run_id)[-1] == "fields_corrected"


class FailingLlm:
    def __init__(self, problem: LlmProblem) -> None:
        self._problem = problem

    def complete(self, request: LlmRequest) -> LlmReply:
        raise LlmError(self._problem)


@pytest.mark.parametrize(
    ("problem", "attempts"),
    [
        (LlmProblem.RATE_LIMITED, MAX_ATTEMPTS),
        (LlmProblem.UNAVAILABLE, MAX_ATTEMPTS),
        (LlmProblem.INVALID_REPLY, MAX_ATTEMPTS),
        (LlmProblem.REJECTED, 1),
        (LlmProblem.TOO_LONG, 1),
    ],
)
def test_an_llm_problem_is_retried_only_if_that_can_help(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    run_id: UUID,
    problem: LlmProblem,
    attempts: int,
) -> None:
    reader = replace(recorded.reader, llm=FailingLlm(problem))
    worker = Worker(worker_pool, partial(handler.run_check, reader, recorded.llm))

    done = 0
    while worker.run_next_job():
        done += 1
        admin.execute("UPDATE app.jobs SET available_at = now() WHERE status = 'queued'")

    assert done == attempts
    assert run_status(admin, run_id) == "failed"
    assert failure_reason(admin, run_id) == problem.value
    assert events(admin, run_id) == ["check_failed"]


def remove_file(file: Path) -> None:
    file.unlink()


def replace_file(file: Path) -> None:
    file.write_bytes((CERTIFICATES / "expired.pdf").read_bytes())


@pytest.mark.parametrize(
    ("damage", "reason"), [(remove_file, "file_missing"), (replace_file, "file_changed")]
)
def test_a_file_that_is_not_what_was_uploaded_fails_the_run_at_once(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    tenant: Tenant,
    run_id: UUID,
    tmp_path: Path,
    damage: Callable[[Path], None],
    reason: str,
) -> None:
    file = tmp_path / "complete_table.pdf"
    file.write_bytes((CERTIFICATES / file.name).read_bytes())
    use_certificate(admin, tenant, file)
    damage(file)
    reader = replace(recorded.reader, storage=FolderStorage(tmp_path))

    Worker(worker_pool, partial(handler.run_check, reader, recorded.llm)).run_next_job()

    assert run_status(admin, run_id) == "failed"
    assert job_statuses(admin, run_id) == ["failed"]
    assert failure_reason(admin, run_id) == reason


def test_a_file_that_is_not_a_certificate_is_refused_without_the_llm(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant, tmp_path: Path
) -> None:
    file = tmp_path / "invoice.pdf"
    canvas = Canvas(str(file))
    canvas.drawString(60, 700, "INVOICE 20931, total due $59,950.00")
    canvas.save()
    use_certificate(admin, tenant, file)
    run_id = add_run(admin, tenant, as_of=IN_FORCE, confirmed=False)
    add_job(admin, tenant, run_id)
    # It would fail the run for another reason.
    llm = FailingLlm(LlmProblem.REJECTED)
    pictures = PictureReader(draw_page_safely, llm)
    reader = CertificateReader(FolderStorage(tmp_path), read_pdf_safely, llm, pictures=pictures)

    Worker(worker_pool, partial(handler.run_check, reader, llm)).run_next_job()

    assert run_status(admin, run_id) == "failed"
    assert job_statuses(admin, run_id) == ["failed"], "another try cannot help"
    assert failure_reason(admin, run_id) == "not_a_certificate"


def test_an_unsupported_pdf_fails_and_the_worker_takes_the_next_job(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    tenant: Tenant,
    tmp_path: Path,
) -> None:
    file = tmp_path / "broken.pdf"
    file.write_bytes(b"not a PDF")
    use_certificate(admin, tenant, file)
    broken = add_run(admin, tenant, as_of=IN_FORCE, confirmed=False)
    add_job(admin, tenant, broken)
    following = add_run(admin, tenant, as_of=IN_FORCE)
    add_job(admin, tenant, following)
    reader = replace(recorded.reader, storage=FolderStorage(tmp_path))
    worker = Worker(worker_pool, partial(handler.run_check, reader, recorded.llm))

    worker.run_next_job()
    worker.run_next_job()

    assert run_status(admin, broken) == "failed"
    assert failure_reason(admin, broken) == "unreadable"
    assert run_status(admin, following) == "completed"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no memory limit. CI runs this.")
def test_the_worker_command_reads_pdfs_with_limits(
    admin: psycopg.Connection, worker_url: str, tenant: Tenant, tmp_path: Path
) -> None:
    file = tmp_path / "expanding.pdf"
    canvas = Canvas(str(file), pageCompression=1)
    text = canvas.beginText(50, 700)
    for _ in range(25_000):
        text.textOut("the same words again")
    canvas.drawText(text)
    canvas.save()
    use_certificate(admin, tenant, file)
    run_id = add_run(admin, tenant, as_of=IN_FORCE, confirmed=False)
    add_job(admin, tenant, run_id)

    with (
        storage_server() as storage,
        process(
            REAL_WORKER,
            WORKER_DATABASE_URL=worker_url,
            SUPABASE_URL=storage.url,
            SUPABASE_SECRET_KEY=SECRET_KEY,
        ),
    ):
        storage.files[file.name] = file.read_bytes()
        wait_until(lambda: run_status(admin, run_id) == "failed")

    assert failure_reason(admin, run_id) == "too_complex"


class CopiedBoxes:
    """Answers like the model that reads pictures."""

    def __init__(self, problem: LlmProblem | None = None) -> None:
        self.problem = problem
        self.requests = 0

    def complete(self, request: LlmRequest) -> LlmReply:
        self.requests += 1
        if self.problem:
            raise LlmError(self.problem)
        return LlmReply(boxes().model_dump_json(), input_tokens=0, output_tokens=0)


def read_scan(
    pool: ConnectionPool,
    folder: Path,
    admin: psycopg.Connection,
    tenant: Tenant,
    llm: CopiedBoxes | None,
    remark: str = "Work at the example site.",
) -> dict[FieldName, str]:
    """Let the worker read a scan whose hidden text has one wrong letter, and return the states."""
    file = folder / "scan.pdf"
    page = changed(540, {40: remark})
    file.write_bytes(scan(page, changed(304, {250: "GL-SYN-1O01"}, page)))
    use_certificate(admin, tenant, file)
    run_id = add_run(admin, tenant, as_of=IN_FORCE, confirmed=False)
    add_job(admin, tenant, run_id)
    text_llm = FakeTextLlm()
    reader = CertificateReader(
        FolderStorage(folder),
        read_pdf_safely,
        text_llm,
        pictures=PictureReader(draw_page_safely, llm) if llm else None,
    )

    Worker(pool, partial(handler.run_check, reader, text_llm)).run_next_job()

    assert run_status(admin, run_id) == "awaiting_confirmation"
    rows = admin.execute(
        "SELECT name, status FROM app.extracted_fields WHERE check_run_id = %s", [run_id]
    ).fetchall()
    return {FieldName(name): status for name, status in rows}


class FakeTextLlm:
    def complete(self, request: LlmRequest) -> LlmReply:
        assert not request.pictures
        name = "Northwind Example Roofing LLC"
        place = {"field": FieldName.INSURED_NAME, "value": name, "quote": name, "line": 6}
        return LlmReply(json.dumps({"places": [place]}), input_tokens=0, output_tokens=0)


def test_a_scan_is_read_from_its_picture(
    worker_pool: ConnectionPool, tmp_path: Path, admin: psycopg.Connection, tenant: Tenant
) -> None:
    states = read_scan(worker_pool, tmp_path, admin, tenant, CopiedBoxes())

    assert states[FieldName.GENERAL_LIABILITY_POLICY_NUMBER] == "unconfirmed"
    assert states[EXPIRY] == states[FieldName.AUTO_LIABILITY_POLICY_NUMBER] == "found"
    assert read(admin, WITHOUT_PICTURE, tenant.organization_id) == []


def test_the_remarks_of_a_scan_are_saved_with_their_place(
    worker_pool: ConnectionPool, tmp_path: Path, admin: psycopg.Connection, tenant: Tenant
) -> None:
    remark = "General liability: event on 10/03/2026."

    states = read_scan(worker_pool, tmp_path, admin, tenant, CopiedBoxes(), remark)

    [saved] = read(
        admin,
        "SELECT remarks FROM app.check_runs WHERE certificate_id = %s AND remarks IS NOT NULL",
        tenant.certificate_id,
    )
    assert isinstance(saved, dict)
    starts = FieldName.GENERAL_LIABILITY_EFFECTIVE_DATE
    assert (states[EXPIRY], states[starts]) == ("unconfirmed", "unconfirmed")
    assert set(cast("dict[str, list[str]]", saved)["fields"]) == {EXPIRY, starts}
    [place] = cast("dict[str, list[dict[str, object]]]", saved)["places"]
    assert (place["page"], place["quote"]) == (1, remark)


def test_a_scan_is_read_from_its_text_if_the_picture_model_is_used_up(
    worker_pool: ConnectionPool, tmp_path: Path, admin: psycopg.Connection, tenant: Tenant
) -> None:
    llm = CopiedBoxes(LlmProblem.QUOTA_USED_UP)

    states = read_scan(worker_pool, tmp_path, admin, tenant, llm)

    assert llm.requests == 1
    assert states[FieldName.INSURED_NAME] == "found"
    assert "unconfirmed" not in states.values()
    # So that the person knows that the app may have missed values.
    assert read(admin, WITHOUT_PICTURE, tenant.organization_id) == ["system"]


def test_no_picture_is_missed_while_reading_pictures_is_off(
    worker_pool: ConnectionPool, tmp_path: Path, admin: psycopg.Connection, tenant: Tenant
) -> None:
    read_scan(worker_pool, tmp_path, admin, tenant, None)

    assert read(admin, WITHOUT_PICTURE, tenant.organization_id) == []


def test_a_sample_never_uses_the_picture_model() -> None:
    llm = CopiedBoxes()
    sample = next(iter(Sample))
    reader = CertificateReader(
        FolderStorage(CERTIFICATES),
        read_pdf_safely,
        llm,
        pictures=PictureReader(draw_page_safely, llm),
    )

    reading = reader.read(
        CertificateFile(None, sample, hashlib.sha256(sample_pdf(sample)).hexdigest())
    )

    assert reading.fields[EXPIRY].status is FieldStatus.FOUND
    assert llm.requests == 0


def test_an_unexpected_error_while_reading_leaks_nothing(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    run_id: UUID,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def fail(_data: bytes) -> None:
        raise ValueError("Acme Roofing policy GL-1")

    configure_logging("INFO")
    reader = CertificateReader(
        recorded.reader.storage,
        fail,  # pyright: ignore[reportArgumentType]
        recorded.llm,
    )

    Worker(worker_pool, partial(handler.run_check, reader, recorded.llm)).run_next_job()

    assert job_statuses(admin, run_id) == ["queued"]
    logs = capsys.readouterr().out
    assert '"error_type": "ValueError"' in logs
    saved = admin.execute(
        """
        SELECT count(*) FROM langgraph.checkpoint_writes
        WHERE position('Acme'::bytea IN blob) > 0
        """
    ).fetchone()
    assert "Acme" not in logs
    assert saved == (0,)
