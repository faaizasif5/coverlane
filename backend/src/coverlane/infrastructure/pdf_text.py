from collections.abc import Generator
from contextlib import contextmanager
from enum import StrEnum
from io import BytesIO
from operator import itemgetter
from typing import Any

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfminer.pdftypes import resolve1
from pdfminer.psparser import LIT, literal_name
from pdfplumber.page import Page
from pdfplumber.utils.clustering import cluster_objects
from pdfplumber.utils.exceptions import PdfminerException

from coverlane.application.errors import CheckError
from coverlane.domain.document import Box, Document, Line, Word

MAX_BYTES = 5_000_000
MAX_PAGES = 5
# Keeps one request inside the LLM's limit of 8,000 tokens a minute. In our trial, a request used
# about 1,400 tokens plus 0.36 for each character, and we reserve 4,000 for the reply.
MAX_CHARACTERS = 7_000
# With the spaces that keep columns apart, which use few tokens.
_MAX_ALIGNED_CHARACTERS = 30_000

# Words on one line can differ slightly in height, for example in bold. In points.
_LINE_TOLERANCE = 3
# A scan can have a little real text, such as a fax header.
_MIN_WORDS_OVER_IMAGE = 20
_LARGE_IMAGE = 0.5


class PdfProblem(StrEnum):
    TOO_LARGE = "too_large"
    TOO_LONG = "too_long"
    ENCRYPTED = "encrypted"
    SCANNED = "scanned"
    # We can read the labels of a PDF form, but not what was typed into it.
    FILLED_FORM = "filled_form"
    NO_TEXT = "no_text"
    # Reading it would take too much time or memory.
    TOO_COMPLEX = "too_complex"
    UNREADABLE = "unreadable"


class UnsupportedPdfError(CheckError):
    """We cannot read this file."""

    def __init__(self, problem: PdfProblem) -> None:
        super().__init__(problem, can_retry=False)
        self.problem = problem


def read_pdf(data: bytes) -> Document:
    """Read the PDF's text as numbered lines, or raise UnsupportedPdfError."""
    if len(data) > MAX_BYTES:
        raise UnsupportedPdfError(PdfProblem.TOO_LARGE)

    lines: list[Line] = []
    with _parser_errors_hidden(), pdfplumber.open(BytesIO(data)) as pdf:
        if len(pdf.pages) > MAX_PAGES:
            raise UnsupportedPdfError(PdfProblem.TOO_LONG)
        for page in pdf.pages:
            for words in _lines_of_words(page):
                lines.append(Line(len(lines) + 1, page.page_number, words))
            page.close()

    if not lines:
        raise UnsupportedPdfError(PdfProblem.NO_TEXT)
    if (
        sum(len(line.text) for line in lines) > MAX_CHARACTERS
        or sum(len(line.aligned_text) for line in lines) > _MAX_ALIGNED_CHARACTERS
    ):
        raise UnsupportedPdfError(PdfProblem.TOO_LONG)
    return Document(tuple(lines))


def _lines_of_words(page: Page) -> list[tuple[Word, ...]]:
    if _has_filled_form(page):
        raise UnsupportedPdfError(PdfProblem.FILLED_FORM)
    # Nobody could see text outside the page to confirm it.
    left, top, right, bottom = page.bbox
    words = [
        # Fonts can produce NUL characters, which Postgres cannot store.
        word | {"text": text}
        for word in page.extract_words()
        if (text := word["text"].replace("\0", ""))
        and word["x1"] > left
        and word["x0"] < right
        and word["bottom"] > top
        and word["top"] < bottom
    ]
    if _is_scan(page, len(words)):
        raise UnsupportedPdfError(PdfProblem.SCANNED)
    return [
        tuple(
            Word(word["text"], Box(word["x0"], word["top"], word["x1"], word["bottom"]))
            for word in sorted(line, key=itemgetter("x0"))
        )
        for line in cluster_objects(words, itemgetter("top"), tolerance=_LINE_TOLERANCE)
    ]


def _is_scan(page: Page, word_count: int) -> bool:
    if word_count == 0:
        return bool(page.images)
    covered = sum(image["width"] * image["height"] for image in page.images)
    is_mostly_image = covered >= _LARGE_IMAGE * page.width * page.height
    return is_mostly_image and word_count < _MIN_WORDS_OVER_IMAGE


def _has_filled_form(page: Page) -> bool:
    for annotation in page.annots:
        field: dict[str, Any] = annotation["data"]
        # A field with several boxes keeps its value on their shared parent.
        parent: dict[str, Any] = resolve1(field.get("Parent")) or {}
        value = resolve1(field.get("V", parent.get("V")))
        kind = resolve1(field.get("FT", parent.get("FT")))
        # A signature adds no text of its own. An unticked box has the value Off.
        if value and literal_name(kind) != "Sig" and value != LIT("Off"):
            return True
    return False


@contextmanager
def _parser_errors_hidden() -> Generator[None]:
    try:
        yield
    except UnsupportedPdfError:
        raise
    except Exception as error:  # noqa: BLE001 - a broken file can fail anywhere in the parser
        cause = error.args[0] if isinstance(error, PdfminerException) and error.args else error
        if isinstance(cause, PDFPasswordIncorrect):
            problem = PdfProblem.ENCRYPTED
        elif isinstance(cause, (MemoryError, SystemError)):
            # Out of memory, Python can lose the MemoryError and raise SystemError instead.
            problem = PdfProblem.TOO_COMPLEX
        else:
            problem = PdfProblem.UNREADABLE
        raise UnsupportedPdfError(problem) from None
