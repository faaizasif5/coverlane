import re
from collections.abc import Generator
from contextlib import contextmanager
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

from coverlane.application.pdf import PdfProblem, UnsupportedPdfError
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
_CONTROL_CHARACTER = re.compile(r"[\x00-\x1f\x7f]")
# How pdfplumber writes a character that its font has no letter for, and a tab, which some scanners
# write around words.
_UNKNOWN = re.compile(r"\(cid:\d+\)")
_TAB = "(cid:9)"
_TABS_AROUND = re.compile(r"^(?:\(cid:9\))+|(?:\(cid:9\))+$")


def read_pdf(data: bytes) -> Document:
    """Read the PDF's text as numbered lines, or raise UnsupportedPdfError."""
    if len(data) > MAX_BYTES:
        raise UnsupportedPdfError(PdfProblem.TOO_LARGE)

    rows: list[tuple[int, tuple[Word, ...]]] = []
    # The same without tabs.
    cleaned: list[tuple[int, tuple[Word, ...]]] = []
    widths: list[float] = []
    scanned = False
    with _parser_errors_hidden(), pdfplumber.open(BytesIO(data)) as pdf:
        if len(pdf.pages) > MAX_PAGES:
            raise UnsupportedPdfError(PdfProblem.TOO_LONG)
        for page in pdf.pages:
            on_page = [(page.page_number, words) for words in _lines_of_words(page)]
            rows += on_page
            widths.append(float(page.width))
            is_scanned = _is_mostly_images(page, _visible_part(page))
            scanned = scanned or is_scanned
            if is_scanned and any(_TAB in word.text for _, words in on_page for word in words):
                on_page = [(page.page_number, words) for words in _lines_of_words(page, tabs=False)]
            cleaned += on_page
            page.close()

    # A font can also use the number of the tab for a letter or a digit. Then it has others like it.
    unknown = {code for _, words in rows for word in words for code in _UNKNOWN.findall(word.text)}
    if unknown == {_TAB}:
        rows = cleaned
    lines = [Line(number, page, words) for number, (page, words) in enumerate(rows, start=1)]
    if not lines:
        raise UnsupportedPdfError(PdfProblem.NO_TEXT)
    if (
        sum(len(line.text) for line in lines) > MAX_CHARACTERS
        or sum(len(line.aligned_text) for line in lines) > _MAX_ALIGNED_CHARACTERS
    ):
        raise UnsupportedPdfError(PdfProblem.TOO_LONG)
    return Document(tuple(lines), scanned, tuple(widths))


def _lines_of_words(page: Page, *, tabs: bool = True) -> list[tuple[Word, ...]]:
    if _has_filled_form(page):
        raise UnsupportedPdfError(PdfProblem.FILLED_FORM)
    visible = _visible_part(page)
    words = [
        # Fonts can produce control characters. Nobody could see them to confirm them.
        word | {"text": text}
        for word in (page.extract_words() if tabs else _words_without_tabs(page))
        if (text := _CONTROL_CHARACTER.sub("", word["text"]))
        # Nobody could see text outside the visible part to confirm it.
        and word["x1"] > visible.left
        and word["x0"] < visible.right
        and word["bottom"] > visible.top
        and word["top"] < visible.bottom
    ]
    if _is_scan(page, visible, len(words)):
        raise UnsupportedPdfError(PdfProblem.SCANNED)
    return [
        tuple(
            Word(
                word["text"],
                # From the corner of what a viewer shows, so the box can be drawn over the page.
                Box(
                    word["x0"] - visible.left,
                    word["top"] - visible.top,
                    word["x1"] - visible.left,
                    word["bottom"] - visible.top,
                ),
            )
            for word in sorted(line, key=itemgetter("x0"))
        )
        for line in cluster_objects(words, itemgetter("top"), tolerance=_LINE_TOLERANCE)
    ]


def _words_without_tabs(page: Page) -> list[dict[str, Any]]:
    """Return the words without the tabs around them, which would make their boxes wider."""
    words: list[dict[str, Any]] = []
    for word in page.extract_words(return_chars=True):
        characters: list[dict[str, Any]] = word["chars"]
        places = [index for index, each in enumerate(characters) if each["text"] != _TAB]
        if not places:
            continue
        kept = characters[places[0] : places[-1] + 1]
        # pdfplumber's text of the word has joined letters as separate ones.
        text = _TABS_AROUND.sub("", word["text"])
        sides = {"x0": min(each["x0"] for each in kept), "x1": max(each["x1"] for each in kept)}
        words.append(word | sides | {"text": text})
    return words


def _visible_part(page: Page) -> Box:
    """Return the part inside the crop box, where pdfplumber measures positions.

    pdfplumber's own crop box is wrong for rotated pages, and its page includes the hidden edges.
    """
    media, crop = (
        (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        for x0, y0, x1, y1 in (page.page_obj.mediabox, page.page_obj.cropbox)
    )
    # How much is hidden on the left, top, right and bottom, before the page is turned.
    hidden = [
        max(crop[0] - media[0], 0),
        max(media[3] - crop[3], 0),
        max(media[2] - crop[2], 0),
        max(crop[1] - media[1], 0),
    ]
    if hidden[0] + hidden[2] >= media[2] - media[0] or hidden[1] + hidden[3] >= media[3] - media[1]:
        # Viewers ignore a crop box that would hide the whole page.
        hidden = [0, 0, 0, 0]
    # Each quarter turn clockwise moves the bottom to the left, the left to the top, and so on.
    turns = page.rotation // 90
    left, top, right, bottom = hidden[-turns:] + hidden[:-turns] if turns else hidden
    x0, y0, x1, y1 = page.mediabox
    return Box(x0 + left, y0 + top, x1 - right, y1 - bottom)


def _is_scan(page: Page, visible: Box, word_count: int) -> bool:
    if word_count == 0:
        return bool(page.images)
    return word_count < _MIN_WORDS_OVER_IMAGE and _is_mostly_images(page, visible)


def _is_mostly_images(page: Page, visible: Box) -> bool:
    covered = sum(image["width"] * image["height"] for image in page.images)
    area = (visible.right - visible.left) * (visible.bottom - visible.top)
    return bool(covered >= _LARGE_IMAGE * area)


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
