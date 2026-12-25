"""A certificate like a scan: a picture of a page, with recognized text behind it.

The page only has the labels that the code looks for. It is not a copy of the industry's form.
"""

# reportlab and pypdfium2 have incomplete types.
# pyright: reportMissingTypeStubs=false, reportUnknownMemberType=false
# pyright: reportUnknownVariableType=false, reportUnknownArgumentType=false, reportArgumentType=false

from io import BytesIO
from typing import Any, Literal

import pypdfium2
from reportlab.pdfgen.canvas import Canvas

from coverlane.application.boxes import Boxes

_WIDTH, _HEIGHT = 612, 792
_VISIBLE, _INVISIBLE = 0, 3

# Each line has its place from the top, and each text its place from the left.
type Page = dict[int, dict[int, str]]
PAGE: Page = {
    150: {40: "PRODUCER"},
    160: {40: "Harbor Example Agency"},
    170: {310: "INSURER(S) AFFORDING COVERAGE"},
    182: {310: "INSURER A :", 370: "Example Mutual Insurance Co."},
    187: {40: "INSURED"},
    192: {40: "Northwind Example Roofing LLC", 310: "INSURER B :", 370: "Placeholder Casualty"},
    260: {40: "TYPE OF INSURANCE", 200: "ADDL", 222: "SUBR", 250: "POLICY NUMBER", 480: "LIMITS"},
    280: {60: "COMMERCIAL GENERAL LIABILITY", 440: "EACH OCCURRENCE", 540: "$ 1,000,000"},
    292: {440: "PREMISES (Ea occurrence)", 540: "$ 300,000"},
    304: {
        30: "A",
        205: "Y",
        250: "GL-SYN-1001",
        340: "07/01/2026",
        390: "06/30/2027",
        440: "PERSONAL & ADV INJURY",
        540: "$ 1,000,000",
    },
    316: {440: "GENERAL AGGREGATE", 540: "$ 2,000,000"},
    328: {440: "PRODUCTS - COMP/OP AGG", 540: "$ 2,000,000"},
    352: {60: "AUTOMOBILE LIABILITY", 440: "COMBINED SINGLE LIMIT", 540: "$ 3,000,000"},
    366: {30: "B", 250: "AU-SYN-2002", 340: "09/15/2026", 390: "09/14/2027"},
    400: {60: "UMBRELLA LIAB", 440: "EACH OCCURRENCE", 540: "$ 5,000,000"},
    440: {60: "WORKERS COMPENSATION", 440: "E.L. EACH ACCIDENT", 540: "$ 500,000"},
    520: {40: "DESCRIPTION OF OPERATIONS / LOCATIONS / VEHICLES"},
    540: {40: "Work at the example site."},
    640: {40: "CERTIFICATE HOLDER", 310: "CANCELLATION"},
    660: {40: "Sample General Contractors Inc."},
}


def changed(top: int, texts: dict[int, str]) -> Page:
    return PAGE | {top: PAGE.get(top, {}) | texts}


GENERAL: dict[str, Any] = {
    "kind": "general",
    "letter": "A",
    "addl_insd": "Y",
    "subr_wvd": None,
    "policy_number": "GL-SYN-1001",
    "effective": "07/01/2026",
    "expiry": "06/30/2027",
    "each_occurrence": "$ 1,000,000",
    "aggregate": "$ 2,000,000",
}
AUTO: dict[str, Any] = GENERAL | {
    "kind": "auto",
    "letter": "B",
    "addl_insd": None,
    "policy_number": "AU-SYN-2002",
    "effective": "09/15/2026",
    "expiry": "09/14/2027",
    "each_occurrence": "$ 3,000,000",
    "aggregate": None,
}
INSURERS = {"A": "Example Mutual Insurance Co.", "B": "Placeholder Casualty"}


def boxes(*rows: dict[str, Any], **others: Any) -> Boxes:  # noqa: ANN401
    copied: dict[str, Any] = {
        "insured": "Northwind Example Roofing LLC",
        "certificate_holder": "Sample General Contractors Inc.",
        "insurers": INSURERS,
        "rows": rows or (GENERAL, AUTO),
        "remarks": {"additional_insured": None, "waiver_of_subrogation": None},
    }
    return Boxes.model_validate(copied | others)


def scan(page: Page, recognized: Page | None = None, *, dots_per_inch: int = 100) -> bytes:
    """Return a PDF that shows a picture of the page. Behind it is the recognized text."""
    drawn = Canvas(original := BytesIO(), pagesize=(_WIDTH, _HEIGHT))
    _write(drawn, page, _VISIBLE)
    drawn.save()
    picture = pypdfium2.PdfDocument(original.getvalue())[0].render(scale=dots_per_inch / 72)

    canvas = Canvas(result := BytesIO(), pagesize=(_WIDTH, _HEIGHT))
    canvas.drawInlineImage(picture.to_pil(), 0, 0, _WIDTH, _HEIGHT)
    _write(canvas, page if recognized is None else recognized, _INVISIBLE)
    canvas.save()
    return result.getvalue()


def _write(canvas: Canvas, page: Page, mode: Literal[0, 3]) -> None:
    for top, texts in page.items():
        for left, words in texts.items():
            text = canvas.beginText(left, _HEIGHT - top - 7)
            text.setFont("Helvetica", 7)
            text.setTextRenderMode(mode)
            text.textOut(words)
            canvas.drawText(text)
