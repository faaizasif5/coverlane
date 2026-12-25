"""Draws a page as pictures for the model, with private areas covered."""

# pypdfium2 has incomplete types.
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false
# pyright: reportUnknownVariableType=false, reportUnknownArgumentType=false, reportArgumentType=false

from io import BytesIO
from math import cos, radians
from typing import cast

import pypdfium2
import pypdfium2.raw
from PIL import Image, ImageDraw

from coverlane.application.cover import areas_to_cover
from coverlane.application.pdf import PdfProblem, UnsupportedPdfError
from coverlane.infrastructure.pdf_text import read_pdf

_PIXELS_PER_POINT = 200 / 72
# A legal page has 2,800. The file chooses its page size, so it must not choose ours.
_MAX_PIXELS = 2_800
# The model reads two halves much better than one page. They overlap, so no line is cut in both.
_HALVES = ((0, 0.52), (0.36, 1))


def draw_page(data: bytes, page_number: int) -> tuple[bytes, ...]:
    """Return the top and the bottom of the page as PNG files, or raise UnsupportedPdfError."""
    lines = [line for line in read_pdf(data).lines if line.page == page_number]
    try:
        page = pypdfium2.PdfDocument(data)[page_number - 1]
        width, height = page.get_size()
        if width > height or not _is_upright(page):
            # It was scanned sideways or upside down. Nobody knows where its private areas are.
            raise UnsupportedPdfError(PdfProblem.UNREADABLE)
        scale = min(_PIXELS_PER_POINT, _MAX_PIXELS / max(width, height))
        bitmap = page.render(scale=scale, grayscale=True)
        image = cast(Image.Image, bitmap.to_pil()).convert("L")
    except pypdfium2.PdfiumError:
        raise UnsupportedPdfError(PdfProblem.UNREADABLE) from None
    except MemoryError:
        raise UnsupportedPdfError(PdfProblem.TOO_COMPLEX) from None

    draw = ImageDraw.Draw(image)
    for area in areas_to_cover(lines, width, height):
        box = [scale * each for each in (area.left, area.top, area.right, area.bottom)]
        draw.rectangle(box, fill="black")
    return tuple(_png(image, *half) for half in _HALVES)


def _is_upright(page: pypdfium2.PdfPage) -> bool:
    """Whether most of the text stands upright as the page is shown, also if the file turns it."""
    text, turned = page.get_textpage(), radians(page.get_rotation())
    count = text.count_chars()
    angles = (pypdfium2.raw.FPDFText_GetCharAngle(text, index) for index in range(count))
    # Both run clockwise. Crooked scans are only a few degrees off.
    return sum(cos(angle + turned) > cos(radians(45)) for angle in angles) >= count / 2


def _png(image: Image.Image, start: float, end: float) -> bytes:
    file = BytesIO()
    part = (0, int(start * image.height), image.width, int(end * image.height))
    image.crop(part).save(file, "PNG")
    return file.getvalue()
