"""The picture of a page, with private areas covered, as it is sent to the model."""

# reportlab and pypdfium2 have incomplete types.
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false

from io import BytesIO

import pypdfium2
import pytest
from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from coverlane.application.pdf import PdfProblem, UnsupportedPdfError
from coverlane.infrastructure.pdf_picture import draw_page
from coverlane.infrastructure.pdf_process import PdfLimits, draw_page_safely
from tests.unit.test_pdf_process import expanding_pdf


def pdf(*pages: list[tuple[float, float, str]], size: tuple[float, float] = (612, 792)) -> bytes:
    buffer = BytesIO()
    canvas = Canvas(buffer, pagesize=size)
    for page in pages:
        for x, top, text in page:
            canvas.drawString(x, size[1] - top - 9, text)
        canvas.showPage()
    canvas.save()
    return buffer.getvalue()


def picture(data: bytes) -> Image.Image:
    return Image.open(BytesIO(data))


def darkest(image: Image.Image, area: tuple[float, float, float, float]) -> tuple[float, float]:
    scale = image.width / 612
    lowest, highest = image.crop(tuple(round(each * scale) for each in area)).getextrema()  # pyright: ignore[reportArgumentType]
    return lowest, highest  # pyright: ignore[reportReturnType]


TEXT = [(40.0, 230.0, "Northwind Example Roofing LLC"), (400.0, 720.0, "Sam Sample")]


def test_a_page_becomes_two_halves_that_overlap() -> None:
    top, bottom = (picture(half) for half in draw_page(pdf(TEXT), 1))

    assert (top.format, top.mode, top.width) == ("PNG", "L", 1700)
    assert top.height + bottom.height > 2200
    # Readable text on white.
    lowest, highest = darkest(top, (40, 225, 200, 245))
    assert lowest < 100
    assert highest == 255


def test_the_signature_is_black_in_the_picture() -> None:
    _, bottom = (picture(half) for half in draw_page(pdf(TEXT), 1))
    start = 0.36 * 792

    assert darkest(bottom, (390, 715 - start, 500, 735 - start)) == (0, 0)


def test_only_the_chosen_page_is_drawn() -> None:
    data = pdf([(40, 230, "One")], [(40, 330, "Two")])

    first, second = (picture(draw_page(data, page)[0]) for page in (1, 2))

    assert darkest(first, (40, 225, 80, 245))[0] < 100
    assert darkest(second, (40, 225, 80, 245)) == (255, 255)


def test_a_huge_page_stays_a_small_picture() -> None:
    top, _ = (picture(half) for half in draw_page(pdf(TEXT, size=(6120, 7920)), 1))

    assert max(top.size) <= 2800


def test_a_sideways_page_is_not_drawn() -> None:
    """Nobody knows where its private areas are."""
    with pytest.raises(UnsupportedPdfError):
        draw_page(pdf(TEXT, size=(792, 612)), 1)


def turned_pdf(text: int, page: int) -> bytes:
    """Text turned to the left on the paper, and paper that a viewer turns to the right."""
    size = (612, 792) if page in (0, 180) else (792, 612)
    buffer = BytesIO()
    canvas = Canvas(buffer, pagesize=size)
    canvas.translate(size[0] / 2, size[1] / 2)
    canvas.rotate(text)
    canvas.drawString(-120, 100, "Northwind Example Roofing LLC")
    canvas.drawString(-120, -100, "help@example.com")
    canvas.save()
    document = pypdfium2.PdfDocument(buffer.getvalue())
    document[0].set_rotation(page)
    turned = BytesIO()
    document.save(turned)
    return turned.getvalue()


@pytest.mark.parametrize(("text", "page"), [(180, 0), (0, 180), (90, 0), (270, 0), (270, 90)])
def test_a_page_with_text_that_does_not_stand_upright_is_not_drawn(text: int, page: int) -> None:
    """Its private areas are not where they usually are, and its words cannot be recognized."""
    with pytest.raises(UnsupportedPdfError) as error:
        draw_page(turned_pdf(text, page), 1)

    assert error.value.problem is PdfProblem.UNREADABLE


@pytest.mark.parametrize("both", [0, 90, 180, 270])
def test_a_page_that_the_file_turns_upright_is_drawn(both: int) -> None:
    top, _ = (picture(half) for half in draw_page(turned_pdf(both, both), 1))

    assert darkest(top, (185, 280, 400, 310))[0] < 100


def test_a_few_turned_words_do_not_matter() -> None:
    """For example, a note that a scanner or a fax added along the edge."""
    buffer = BytesIO()
    canvas = Canvas(buffer, pagesize=(612, 792))
    canvas.drawString(40, 500, "Northwind Example Roofing LLC")
    canvas.rotate(90)
    canvas.drawString(100, -20, "Page 1 of 1")
    canvas.save()

    assert len(draw_page(buffer.getvalue(), 1)) == 2


def test_the_process_draws_the_same_picture() -> None:
    assert draw_page_safely(pdf(TEXT), 1) == draw_page(pdf(TEXT), 1)


def test_a_file_that_cannot_be_drawn_keeps_its_problem() -> None:
    with pytest.raises(UnsupportedPdfError) as error:
        draw_page_safely(b"not a PDF", 1)

    assert error.value.problem is PdfProblem.UNREADABLE


def test_a_process_that_cannot_start_is_no_reason_to_give_up() -> None:
    """The text was already read, so the check can go on without the picture."""
    with pytest.raises(UnsupportedPdfError):
        draw_page_safely(pdf(TEXT), 1, PdfLimits(seconds=0.01))


def test_drawing_is_stopped_in_time() -> None:
    with pytest.raises(UnsupportedPdfError, match="too_complex"):
        draw_page_safely(expanding_pdf(500_000), 1, PdfLimits(seconds=4))
