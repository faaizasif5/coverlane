"""A certificate's fields: what the LLM reported, and what a person confirmed."""

import hashlib
from collections.abc import Callable, Mapping, Set
from dataclasses import astuple, dataclass, field
from typing import Any
from uuid import UUID

import psycopg
from psycopg.rows import class_row
from psycopg.types.json import Jsonb

from coverlane.application.audit import SYSTEM, record_event
from coverlane.application.checks import CheckNotFoundError
from coverlane.application.extraction import extract_fields
from coverlane.application.jobs import ClaimedJob, enqueue_job, require_lease
from coverlane.application.llm import Llm
from coverlane.application.pdf import PdfProblem, UnsupportedPdfError
from coverlane.application.picture import PictureReader, needs_picture
from coverlane.application.recognition import is_certificate
from coverlane.application.samples import Sample, SavedReplies, sample_pdf
from coverlane.application.storage import FileError, FileProblem, Storage
from coverlane.domain.certificate import (
    Evidence,
    ExtractedField,
    FieldName,
    FieldStatus,
    FieldValue,
    Reading,
    Remarks,
    has_valid_type,
    value_from_text,
    value_to_text,
)
from coverlane.domain.document import Box, Document

# In the audit log, where the review looks for it.
READ_WITHOUT_PICTURE = "read_without_picture"


class NotAwaitingConfirmationError(Exception):
    """The run does not exist in this organization, or it is not waiting for its fields."""


class InvalidFieldsError(Exception):
    """A field has no answer, a value of another type, or an unconfirmed value nobody compared.

    Or somebody set remarks aside that the certificate does not have.
    """


@dataclass(frozen=True)
class CertificateFile:
    """Either a file in storage or a sample, which is part of the app."""

    storage_path: str | None
    sample: Sample | None
    sha256: str


@dataclass(frozen=True)
class CertificateReader:
    storage: Storage
    read_pdf: Callable[[bytes], Document]
    llm: Llm
    # For samples, which never use the LLM.
    saved_replies: Llm = field(default_factory=SavedReplies)
    # Without one, every certificate is read from its text.
    pictures: PictureReader | None = None

    def read(self, file: CertificateFile) -> Reading:
        """Return every field, or raise CheckError."""
        data = read_file(self.storage, file)
        document = self.read_pdf(data)
        if file.sample:
            return Reading(extract_fields(self.saved_replies, document))
        if not is_certificate(document):
            raise UnsupportedPdfError(PdfProblem.NOT_A_CERTIFICATE)
        if self.pictures is None:
            return Reading(extract_fields(self.llm, document))
        return self.pictures.read(data, document) or Reading(
            extract_fields(self.llm, document), without_picture=needs_picture(document)
        )


def read_file(storage: Storage, file: CertificateFile) -> bytes:
    """Return exactly the file that was uploaded, or raise FileError."""
    if file.sample:
        data = sample_pdf(file.sample)
    elif file.storage_path:
        data = storage.read(file.storage_path)
    else:
        raise FileError(FileProblem.MISSING)
    if hashlib.sha256(data).hexdigest() != file.sha256:
        raise FileError(FileProblem.CHANGED)
    return data


def find_certificate(
    connection: psycopg.Connection, organization_id: UUID, check_run_id: UUID
) -> CertificateFile:
    with connection.cursor(row_factory=class_row(CertificateFile)) as cursor:
        file = cursor.execute(
            """
            SELECT certificate.storage_path, certificate.sample, certificate.sha256
            FROM app.check_runs AS run
            JOIN app.certificates AS certificate
              ON certificate.organization_id = run.organization_id
              AND certificate.id = run.certificate_id
            WHERE run.organization_id = %s AND run.id = %s
            """,
            [organization_id, check_run_id],
        ).fetchone()
    if file is None:
        raise CheckNotFoundError
    return file


def unread_certificate(connection: psycopg.Connection, job: ClaimedJob) -> CertificateFile | None:
    """Return the run's certificate, or None if its fields are already saved."""
    with connection.cursor(row_factory=class_row(CertificateFile)) as cursor:
        return cursor.execute(
            """
            SELECT certificate.storage_path, certificate.sample, certificate.sha256
            FROM app.check_runs AS run
            JOIN app.certificates AS certificate
              ON certificate.organization_id = run.organization_id
              AND certificate.id = run.certificate_id
            WHERE run.organization_id = %s AND run.id = %s AND NOT EXISTS (
              SELECT FROM app.extracted_fields AS field
              WHERE field.organization_id = run.organization_id AND field.check_run_id = run.id
            )
            """,
            [job.organization_id, job.check_run_id],
        ).fetchone()


def save_fields(connection: psycopg.Connection, job: ClaimedJob, reading: Reading) -> None:
    """Save every field at once. If an earlier attempt already did, keep its fields."""
    require_lease(connection, job)
    if unread_certificate(connection, job) is None:
        return
    with connection.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO app.extracted_fields
              (organization_id, check_run_id, name, status, value, quote, page,
               box_left, box_top, box_right, box_bottom)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            [
                [job.organization_id, job.check_run_id, name, *_columns(field)]
                for name, field in reading.fields.items()
            ],
        )
    if reading.remarks:
        connection.execute(
            "UPDATE app.check_runs SET remarks = %s WHERE organization_id = %s AND id = %s",
            [Jsonb(_remarks_to_json(reading.remarks)), job.organization_id, job.check_run_id],
        )
    if reading.without_picture:
        record_event(
            connection,
            job.organization_id,
            job.check_run_id,
            actor=SYSTEM,
            action=READ_WITHOUT_PICTURE,
        )
    record_event(
        connection, job.organization_id, job.check_run_id, actor=SYSTEM, action="fields_extracted"
    )


def _columns(field: ExtractedField) -> list[object]:
    # Whatever a person sends is trimmed too, so the same value never looks changed.
    value = None if field.value is None else value_to_text(field.value).strip()
    evidence = field.evidence
    if evidence is None:
        return [field.status, value, *[None] * 6]
    box = evidence.box
    return [
        field.status,
        value,
        evidence.quote,
        evidence.page,
        box.left,
        box.top,
        box.right,
        box.bottom,
    ]


def _remarks_to_json(remarks: Remarks) -> dict[str, Any]:
    return {
        "places": [
            {"page": place.page, "quote": place.quote, "box": astuple(place.box)}
            for place in remarks.places
        ],
        "fields": sorted(remarks.fields),
    }


def remarks_from_json(saved: dict[str, Any] | None) -> Remarks | None:
    """Read back what save_fields wrote."""
    if saved is None:
        return None
    return Remarks(
        tuple(
            Evidence(place["page"], Box(*place["box"]), place["quote"]) for place in saved["places"]
        ),
        frozenset(map(FieldName, saved["fields"])),
    )


def confirm_fields(
    connection: psycopg.Connection,
    organization_id: UUID,
    check_run_id: UUID,
    values: Mapping[FieldName, FieldValue | None],
    *,
    compared: Set[FieldName],
    remarks_change_nothing: bool,
    actor: str,
) -> None:
    """Save the values a person confirmed and queue the run, in one transaction.

    None means the certificate does not state that field. An unconfirmed value must be changed, or
    be among those that the person says they compared. If it waits only for the remarks, it is
    enough that they change nothing (ADR 32).
    """
    if set(values) != set(FieldName) or not all(
        value is None or has_valid_type(name, value) for name, value in values.items()
    ):
        raise InvalidFieldsError

    # This also locks the run, so a second confirmation waits here and is then refused.
    run = connection.execute(
        """
        UPDATE app.check_runs SET status = 'queued'
        WHERE organization_id = %s AND id = %s AND status = 'awaiting_confirmation'
        RETURNING remarks
        """,
        [organization_id, check_run_id],
    ).fetchone()
    if run is None:
        raise NotAwaitingConfirmationError
    settled = compared
    if remarks_change_nothing:
        remarks = remarks_from_json(run[0])
        if remarks is None:
            raise InvalidFieldsError
        settled = compared | remarks.fields

    confirmed = {
        name.value: None if value is None else value_to_text(value)
        for name, value in values.items()
    }
    rows = connection.execute(
        """
        SELECT name, status, value FROM app.extracted_fields
        WHERE organization_id = %s AND check_run_id = %s
        """,
        [organization_id, check_run_id],
    ).fetchall()
    if any(
        status == FieldStatus.UNCONFIRMED and confirmed[name] == value and name not in settled
        for name, status, value in rows
    ):
        raise InvalidFieldsError

    connection.execute(
        """
        INSERT INTO app.field_confirmations
          (organization_id, check_run_id, field_values, confirmed_by)
        VALUES (%s, %s, %s, %s)
        """,
        [organization_id, check_run_id, Jsonb(confirmed), actor],
    )
    extracted = {name: value for name, _, value in rows}
    enqueue_job(connection, organization_id, check_run_id)
    if remarks_change_nothing:
        record_event(
            connection, organization_id, check_run_id, actor=actor, action="remarks_set_aside"
        )
    record_event(
        connection,
        organization_id,
        check_run_id,
        actor=actor,
        action="fields_confirmed" if confirmed == extracted else "fields_corrected",
    )


def find_confirmed_fields(
    connection: psycopg.Connection, job: ClaimedJob
) -> dict[FieldName, FieldValue | None] | None:
    """Return the values a person confirmed, or None if nobody has yet."""
    row = connection.execute(
        """
        SELECT field_values FROM app.field_confirmations
        WHERE organization_id = %s AND check_run_id = %s
        """,
        [job.organization_id, job.check_run_id],
    ).fetchone()
    if row is None:
        return None
    texts: dict[str, str | None] = row[0]
    return {
        name: None if (text := texts[name]) is None else value_from_text(name, text)
        for name in FieldName
    }
