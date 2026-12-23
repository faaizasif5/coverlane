"""Uploaded PDFs are untrusted, so every kind of bad file must give a clear error."""

# reportlab leaves some of its own types incomplete.
# pyright: reportUnknownMemberType=false

from collections.abc import Callable
from io import BytesIO
from types import SimpleNamespace
from typing import cast

import pytest
from pdfplumber.page import Page
from pdfplumber.utils.exceptions import PdfminerException
from PIL import Image
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen.canvas import Canvas

from coverlane.application.pdf import PdfProblem, UnsupportedPdfError
from coverlane.infrastructure import pdf_text
from coverlane.infrastructure.pdf_text import (
    MAX_BYTES,
    MAX_CHARACTERS,
    MAX_PAGES,
    read_pdf,
)
from evals.certificates import DATA


def pdf(draw: Callable[[Canvas], object], encrypt: StandardEncryption | None = None) -> bytes:
    buffer = BytesIO()
    canvas = Canvas(buffer, encrypt=encrypt)
    draw(canvas)
    canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def write(canvas: Canvas) -> None:
    canvas.drawString(72, 700, "Secret Name Roofing")


def draw_scan(canvas: Canvas) -> None:
    # An inline one-pixel image that fills the page, as a scanner would produce.
    canvas.drawInlineImage(Image.new("RGB", (1, 1)), 0, 0, 600, 800)


def text_then_scan(canvas: Canvas) -> None:
    write(canvas)
    canvas.showPage()
    draw_scan(canvas)


def scan_with_fax_header(canvas: Canvas) -> None:
    draw_scan(canvas)
    canvas.drawString(10, 790, "FAX 1/1")


def filled_form(canvas: Canvas) -> None:
    write(canvas)
    canvas.acroForm.textfield(name="insured", value="Acme", x=72, y=600, width=100, height=20)


def empty_form(canvas: Canvas) -> None:
    write(canvas)
    canvas.acroForm.textfield(name="insured", value="", x=72, y=600, width=100, height=20)


def text_over_background(canvas: Canvas) -> None:
    draw_scan(canvas)
    for index in range(10):
        canvas.drawString(72, 700 - index * 20, "Real text over a logo")


def text_off_the_page(canvas: Canvas) -> None:
    write(canvas)
    canvas.drawString(40_000, 700, "Hidden")


def too_many_pages(canvas: Canvas) -> None:
    for _ in range(MAX_PAGES):
        write(canvas)
        canvas.showPage()
    write(canvas)


def too_much_text(canvas: Canvas) -> None:
    for index in range(MAX_CHARACTERS // 100 + 1):
        canvas.drawString(10, 800 - index * 5, "x" * 100)


def test_numbers_the_lines_across_pages() -> None:
    document = read_pdf((DATA / "complete_two_pages.pdf").read_bytes())

    assert [line.number for line in document.lines] == list(range(1, len(document.lines) + 1))
    assert document.lines[2].text == "Insd Northwind Example Roofing LLC"
    assert document.lines[-1].text == "Holder Sample General Contractors Inc."
    assert (document.lines[0].page, document.lines[-1].page) == (1, 2)


@pytest.mark.parametrize("draw", [empty_form, text_over_background])
def test_harmless_forms_and_images_are_read(draw: Callable[[Canvas], object]) -> None:
    assert read_pdf(pdf(draw)).lines


def test_nul_characters_are_removed() -> None:
    """Postgres cannot store them, and a font can produce them."""
    word = {"x0": 1, "x1": 9, "top": 1, "bottom": 9}
    page = SimpleNamespace(
        annots=[],
        images=[],
        bbox=(0, 0, 100, 100),
        width=100,
        height=100,
        extract_words=lambda: [{**word, "text": "Ro\0ofing"}, {**word, "text": "\0"}],
    )

    (line,) = pdf_text._lines_of_words(cast(Page, page))  # pyright: ignore[reportPrivateUsage]

    assert [found.text for found in line] == ["Roofing"]


@pytest.mark.parametrize("error", [MemoryError(), SystemError("returned NULL")])
def test_running_out_of_memory_is_too_complex(
    monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    def fail(_: object) -> None:
        raise PdfminerException(error)

    monkeypatch.setattr(pdf_text, "_lines_of_words", fail)

    with pytest.raises(UnsupportedPdfError, match="too_complex"):
        read_pdf(pdf(write))


def test_text_off_the_page_is_ignored() -> None:
    """Nobody could see it to confirm it."""
    assert [line.text for line in read_pdf(pdf(text_off_the_page)).lines] == ["Secret Name Roofing"]


@pytest.mark.parametrize(
    ("data", "problem"),
    [
        pytest.param(b"", PdfProblem.UNREADABLE, id="empty"),
        pytest.param(b"not a pdf", PdfProblem.UNREADABLE, id="not a PDF"),
        pytest.param(pdf(write)[:300], PdfProblem.UNREADABLE, id="cut short"),
        pytest.param(pdf(write, StandardEncryption("x")), PdfProblem.ENCRYPTED, id="encrypted"),
        pytest.param(pdf(draw_scan), PdfProblem.SCANNED, id="scan"),
        pytest.param(pdf(text_then_scan), PdfProblem.SCANNED, id="one page is a scan"),
        pytest.param(pdf(scan_with_fax_header), PdfProblem.SCANNED, id="scan with a header"),
        pytest.param(pdf(filled_form), PdfProblem.FILLED_FORM, id="filled form"),
        pytest.param(pdf(lambda _: None), PdfProblem.NO_TEXT, id="blank"),
        pytest.param(pdf(too_many_pages), PdfProblem.TOO_LONG, id="too many pages"),
        pytest.param(pdf(too_much_text), PdfProblem.TOO_LONG, id="too much text"),
        pytest.param(b"%PDF-" + b"0" * MAX_BYTES, PdfProblem.TOO_LARGE, id="too large"),
    ],
)
def test_a_bad_file_gives_a_clear_error(data: bytes, problem: PdfProblem) -> None:
    with pytest.raises(UnsupportedPdfError) as caught:
        read_pdf(data)

    assert caught.value.problem is problem
    assert str(caught.value) == problem.value
    # The parser's own error could quote the document.
    assert caught.value.__cause__ is None
    assert caught.value.__suppress_context__ or caught.value.__context__ is None
