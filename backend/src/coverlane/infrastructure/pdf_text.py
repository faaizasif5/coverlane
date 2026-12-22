from collections.abc import Generator
from contextlib import contextmanager
from enum import StrEnum
from io import BytesIO
from operator import itemgetter

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect
from pdfplumber.page import Page
from pdfplumber.utils.clustering import cluster_objects
from pdfplumber.utils.exceptions import PdfminerException

from coverlane.domain.document import Box, Document, Line, Word

MAX_BYTES = 5_000_000
MAX_PAGES = 5
# Keeps one request well inside the LLM's limit of 8,000 tokens a minute.
MAX_CHARACTERS = 12_000
# With the spaces that keep columns apart, which use few tokens.
_MAX_ALIGNED_CHARACTERS = 30_000

# Words on one line can differ slightly in height, for example in bold. In points.
_LINE_TOLERANCE = 3


class PdfProblem(StrEnum):
    TOO_LARGE = "too_large"
    TOO_LONG = "too_long"
    ENCRYPTED = "encrypted"
    SCANNED = "scanned"
    NO_TEXT = "no_text"
    UNREADABLE = "unreadable"


class UnsupportedPdfError(Exception):
    """We cannot read this file. Holds only the kind of problem, never the document's text."""

    def __init__(self, problem: PdfProblem) -> None:
        super().__init__(problem.value)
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
    words = page.extract_words()
    if not words and page.images:
        raise UnsupportedPdfError(PdfProblem.SCANNED)
    return [
        tuple(
            Word(word["text"], Box(word["x0"], word["top"], word["x1"], word["bottom"]))
            for word in sorted(line, key=itemgetter("x0"))
        )
        for line in cluster_objects(words, itemgetter("top"), tolerance=_LINE_TOLERANCE)
    ]


@contextmanager
def _parser_errors_hidden() -> Generator[None]:
    try:
        yield
    except UnsupportedPdfError:
        raise
    except Exception as error:  # noqa: BLE001 - a broken file can fail anywhere in the parser
        cause = error.args[0] if isinstance(error, PdfminerException) and error.args else error
        encrypted = isinstance(cause, PDFPasswordIncorrect)
        problem = PdfProblem.ENCRYPTED if encrypted else PdfProblem.UNREADABLE
        raise UnsupportedPdfError(problem) from None
