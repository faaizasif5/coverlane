"""Uploaded PDFs are untrusted, so every kind of bad file must give a clear error."""

# reportlab and pypdfium2 leave some of their own types incomplete.
# pyright: reportUnknownMemberType=false, reportMissingTypeStubs=false

import re
from collections.abc import Callable
from io import BytesIO
from types import SimpleNamespace
from typing import cast

import pypdfium2
import pytest
from pdfplumber.page import Page
from pdfplumber.utils.exceptions import PdfminerException
from PIL import Image, ImageOps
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


def test_text_over_a_large_image_counts_as_scanned() -> None:
    """A scanner often puts the text it recognized behind the picture."""
    assert read_pdf(pdf(text_over_background)).scanned
    assert not read_pdf(pdf(write)).scanned


def test_control_characters_are_removed() -> None:
    """A font can produce them. Nobody can see them, and a confirmed value may not hold any."""
    word = {"x0": 1, "x1": 9, "top": 1, "bottom": 9}
    page = SimpleNamespace(
        annots=[],
        images=[],
        mediabox=(0, 0, 100, 100),
        rotation=0,
        page_obj=SimpleNamespace(mediabox=(0, 0, 100, 100), cropbox=(0, 0, 100, 100)),
        extract_words=lambda: [{**word, "text": "Ro\0of\x01ing\x7f"}, {**word, "text": "\0"}],
    )

    (line,) = pdf_text._lines_of_words(cast(Page, page))  # pyright: ignore[reportPrivateUsage]

    assert [found.text for found in line] == ["Roofing"]


def with_unknown_letters(*texts: str, scanned: bool = True) -> bytes:
    """Return a PDF with a tab for each { and another character without a letter for each }."""
    canvas = Canvas(buffer := BytesIO(), pageCompression=0)
    text_over_background(canvas)
    if not scanned:
        # Only the page before it is a scan.
        canvas.showPage()
    for index, text in enumerate(texts):
        canvas.drawString(72, 300 - index * 20, text)
    canvas.save()
    return buffer.getvalue().replace(b"{", b"\t").replace(b"}", b"\x02")


def test_a_tab_behind_a_scan_is_a_space() -> None:
    """Some scanners write one between columns. Fonts have no letter for it."""
    document = read_pdf(with_unknown_letters("$ {1,000,000", "LLC{", "{", "Holder"))

    assert [line.text for line in document.lines][-3:] == ["$ 1,000,000", "LLC", "Holder"]
    assert [line.number for line in document.lines] == list(range(1, len(document.lines) + 1))


def test_a_tab_does_not_count_for_the_place_of_a_word() -> None:
    """Otherwise a letter could seem to be in the column before it."""
    # pdfplumber writes a joined letter as two.
    texts = ["(cid:9)", "(cid:9)", "P", "a", "ci", "\ufb01", "c", "(cid:9)"]
    chars = [{"text": text, "x0": 10 * i, "x1": 10 * i + 9} for i, text in enumerate(texts)]
    word: dict[str, object] = {
        "text": "".join(texts).replace("\ufb01", "fi"),
        "x0": 0,
        "x1": 79,
        "top": 1,
        "bottom": 9,
    }

    def extract_words(*, return_chars: bool) -> list[dict[str, object]]:
        assert return_chars
        return [word | {"chars": chars}]

    page = SimpleNamespace(
        annots=[],
        images=[],
        mediabox=(0, 0, 100, 100),
        rotation=0,
        page_obj=SimpleNamespace(mediabox=(0, 0, 100, 100), cropbox=(0, 0, 100, 100)),
        extract_words=extract_words,
    )

    ((found,),) = pdf_text._lines_of_words(  # pyright: ignore[reportPrivateUsage]
        cast(Page, page), tabs=False
    )

    assert (found.text, found.box.left, found.box.right) == ("Pacific", 20, 69)


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        pytest.param(with_unknown_letters("00{", "}"), "00(cid:9)", id="other unknown letters"),
        pytest.param(
            with_unknown_letters("00{", scanned=False), "00(cid:9)", id="page that is no scan"
        ),
        pytest.param(with_unknown_letters("1{0"), "1(cid:9)0", id="inside a word"),
    ],
)
def test_what_only_looks_like_a_tab_stays(data: bytes, expected: str) -> None:
    """In a font of its own, it can be any letter or digit."""
    assert expected in [line.text for line in read_pdf(data).lines]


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


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
@pytest.mark.parametrize("crop", [None, (50, 60, 550, 750), (-50, -50, 700, 900)])
@pytest.mark.parametrize("media", ["0 0 600 800", "20 40 600 800"])
def test_a_position_is_where_the_page_shows_the_word(
    media: str, crop: tuple[int, int, int, int] | None, rotation: int
) -> None:
    """The browser draws only the visible part of a page, so positions start at its corner."""

    def draw(canvas: Canvas) -> None:
        canvas.setPageSize((600, 800))
        if crop:
            canvas.setCropBox(crop)
        canvas.setPageRotation(rotation)
        canvas.drawString(150, 650, "HHHHHHHH")

    # reportlab swaps the sides of a turned page, and its pages always start at zero.
    data, changed = re.subn(rb"/MediaBox \[[^]]*]", f"/MediaBox [ {media} ]".encode(), pdf(draw))
    assert changed == 1

    ((word,),) = [line.words for line in read_pdf(data).lines]
    image = cast(Image.Image, pypdfium2.PdfDocument(data)[0].render(scale=1).to_pil())
    ink = ImageOps.invert(image.convert("L")).getbbox()

    # The box also has room above and below the letters.
    box = (word.box.left, word.box.top, word.box.right, word.box.bottom)
    assert box == pytest.approx(ink, abs=3)


def test_a_crop_box_that_would_hide_the_whole_page_is_ignored() -> None:
    def draw(canvas: Canvas) -> None:
        canvas.setCropBox((9000, 9000, 9100, 9100))
        write(canvas)

    assert read_pdf(pdf(draw)) == read_pdf(pdf(write))


@pytest.mark.parametrize("rotation", [0, 180])
def test_text_hidden_by_the_crop_box_is_not_read(rotation: int) -> None:
    def draw(canvas: Canvas) -> None:
        canvas.setPageSize((600, 800))
        canvas.setCropBox((50, 50, 550, 750))
        canvas.setPageRotation(rotation)
        write(canvas)
        canvas.drawString(72, 770, "Hidden above")
        canvas.drawString(72, 20, "Hidden below")

    ((*words,),) = [line.words for line in read_pdf(pdf(draw)).lines]

    # Upside down, the letters are read backwards.
    assert {word.text for word in words} <= {
        "Secret",
        "Name",
        "Roofing",
        "terceS",
        "emaN",
        "gnifooR",
    }
    assert len(words) == 3


def test_a_scan_that_fills_only_the_visible_part_is_a_scan() -> None:
    def draw(canvas: Canvas) -> None:
        canvas.setPageSize((600, 800))
        canvas.setCropBox((0, 0, 300, 400))
        canvas.drawInlineImage(Image.new("RGB", (1, 1)), 0, 0, 300, 400)
        canvas.drawString(10, 390, "FAX 1/1")

    with pytest.raises(UnsupportedPdfError) as error:
        read_pdf(pdf(draw))

    assert error.value.problem is PdfProblem.SCANNED
