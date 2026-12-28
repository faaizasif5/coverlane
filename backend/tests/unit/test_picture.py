"""When the picture is used, and what happens when it cannot be."""

import json
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any

import pytest
from test_extraction import FakeLlm, document
from test_witness import document as certificate

from coverlane.application.llm import LlmError, LlmProblem, LlmReply, LlmRequest, request_key
from coverlane.application.pdf import PdfProblem, UnsupportedPdfError
from coverlane.application.picture import PictureReader, needs_picture
from coverlane.domain.certificate import FieldName, FieldStatus
from coverlane.domain.document import Document
from coverlane.infrastructure.pdf_picture import draw_page
from coverlane.infrastructure.pdf_text import read_pdf
from tests.scans import AUTO, GENERAL, PAGE, boxes, changed, scan

HALVES = (b"top", b"bottom")
REPLY = boxes().model_dump_json()


@dataclass
class Drawing:
    pages: list[int] = field(default_factory=list[int])

    def __call__(self, data: bytes, page: int) -> tuple[bytes, ...]:
        self.pages.append(page)
        return HALVES


@dataclass
class FailingLlm:
    problem: LlmProblem

    def complete(self, request: LlmRequest) -> LlmReply:
        raise LlmError(self.problem)


def test_the_pictures_are_sent_and_the_reply_is_compared() -> None:
    llm = FakeLlm(REPLY)

    reading = PictureReader(Drawing(), llm).read(b"", certificate(PAGE))

    assert reading
    assert reading.fields[FieldName.GENERAL_LIABILITY_POLICY_NUMBER].status is FieldStatus.FOUND
    [request] = llm.requests
    assert request.pictures == HALVES
    # Nothing from the document is in the text, because the text on a scan is damaged.
    assert "GL-SYN-1001" not in request.instructions + request.content


def test_a_scan_with_damaged_text_is_read() -> None:
    damaged = changed(304, {250: "GL-SYN-1O01", 340: "O7/0l/2026"})
    data = scan(PAGE, damaged)

    reading = PictureReader(draw_page, FakeLlm(REPLY)).read(data, read_pdf(data))

    assert reading
    number = reading.fields[FieldName.GENERAL_LIABILITY_POLICY_NUMBER]
    starts = reading.fields[FieldName.GENERAL_LIABILITY_EFFECTIVE_DATE]
    assert (number.status, number.value) == (FieldStatus.UNCONFIRMED, "GL-SYN-1001")
    assert (starts.status, starts.value) == (FieldStatus.FOUND, date(2026, 7, 1))


def test_the_page_with_the_form_is_read() -> None:
    draw = Drawing()
    letter = {100: {40: "Please find our certificate attached."}}

    PictureReader(draw, FakeLlm(REPLY)).read(b"", certificate(letter, PAGE))

    assert draw.pages == [2]


def test_a_scan_is_read_from_its_picture_even_if_no_label_is_readable() -> None:
    draw = Drawing()

    PictureReader(draw, FakeLlm(REPLY)).read(b"", replace(document("Noise"), scanned=True))

    assert draw.pages == [1]


@pytest.mark.parametrize("certificates", [1, 2])
def test_a_scan_with_a_letter_is_read_only_if_the_certificate_is_known(certificates: int) -> None:
    draw = Drawing()
    letter = {100: {40: "Please find our certificate attached."}}
    unreadable = {top: texts for top, texts in PAGE.items() if top != 260}
    scanned = certificate(letter, *[unreadable] * certificates)

    PictureReader(draw, FakeLlm(REPLY)).read(b"", scanned)

    assert draw.pages == ([2] if certificates == 1 else [])


def test_other_layouts_are_read_from_their_text() -> None:
    draw = Drawing()

    assert PictureReader(draw, FakeLlm(REPLY)).read(b"", document("Some letter")) is None
    assert draw.pages == []


@pytest.mark.parametrize("problem", LlmProblem)
def test_the_text_is_read_if_the_model_fails(problem: LlmProblem) -> None:
    assert PictureReader(Drawing(), FailingLlm(problem)).read(b"", certificate(PAGE)) is None


def _reply(**changes: Any) -> str:  # noqa: ANN401
    return json.dumps(json.loads(REPLY) | changes)


@pytest.mark.parametrize(
    "reply",
    [
        pytest.param("{", id="not JSON"),
        pytest.param(_reply(rows=[GENERAL | {"kind": "boat"}]), id="unknown policy"),
        pytest.param(_reply(rows=[{"kind": "auto"}]), id="incomplete row"),
        pytest.param(
            _reply(insured=None, certificate_holder=None, rows=[]), id="nothing was copied"
        ),
        pytest.param(
            _reply(
                insured=None,
                certificate_holder=None,
                rows=[AUTO | dict.fromkeys([name for name in AUTO if name != "kind"])],
            ),
            id="empty rows",
        ),
    ],
)
def test_the_text_is_read_if_the_reply_cannot_be_used(
    reply: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert PictureReader(Drawing(), FakeLlm(reply)).read(b"", certificate(PAGE)) is None
    assert "GL-SYN" not in capsys.readouterr().out


def test_the_text_is_read_if_the_page_cannot_be_drawn() -> None:
    def fail(_data: bytes, _page: int) -> tuple[bytes, ...]:
        raise UnsupportedPdfError(PdfProblem.TOO_COMPLEX)

    assert PictureReader(fail, FakeLlm(REPLY)).read(b"", certificate(PAGE)) is None


def test_a_request_with_other_pictures_has_another_key() -> None:
    request = LlmRequest("Read it.", "text", "form", {})

    keys = {request_key(replace(request, pictures=each)) for each in ((), (b"1",), (b"2",))}

    assert len(keys) == 3


@pytest.mark.parametrize(
    ("read", "expected"),
    [
        pytest.param(certificate(PAGE), True, id="the standard form"),
        pytest.param(replace(document("Noise"), scanned=True), True, id="a scan"),
        pytest.param(
            replace(document("Noise", "Noise"), scanned=True), True, id="a scan of any length"
        ),
        pytest.param(document("Some letter"), False, id="another layout with good text"),
    ],
)
def test_only_scans_and_the_standard_form_are_worse_without_their_picture(
    read: Document, *, expected: bool
) -> None:
    assert needs_picture(read) is expected
