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
from coverlane.domain.document import Box, Line, Word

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

# The same certificate, with the labels at the places that they have on the industry's form.
FORM_PAGE: Page = {
    100: {28: "IMPORTANT"},
    131: {22: "PRODUCER"},
    142: {22: "Harbor Example Agency"},
    169: {369: "INSURER(S) AFFORDING COVERAGE", 557: "NAIC #"},
    181: {309: "INSURER A :", 360: "Example Mutual Insurance Co."},
    191: {21: "INSURED"},
    193: {309: "INSURER B :", 360: "Placeholder Casualty"},
    197: {60: "Northwind Example Roofing LLC"},
    205: {309: "INSURER C :"},
    217: {309: "INSURER D :"},
    230: {309: "INSURER E :"},
    242: {309: "INSURER F :"},
    251: {22: "COVERAGES", 158: "CERTIFICATE NUMBER:", 425: "REVISION NUMBER:"},
    296: {177: "ADDL", 197: "SUBR"},
    301: {75: "TYPE OF INSURANCE", 247: "POLICY NUMBER", 499: "LIMITS"},
    312: {53: "COMMERCIAL GENERAL LIABILITY", 428: "EACH OCCURRENCE", 530: "1,000,000"},
    322: {
        22: "A",
        182: "Y",
        214: "GL-SYN-1001",
        337: "07/01/2026",
        384: "06/30/2027",
        428: "PREMISES (Ea occurrence)",
        530: "300,000",
    },
    336: {428: "MED EXP (Any one person)", 530: "5,000"},
    348: {428: "PERSONAL & ADV INJURY", 530: "1,000,000"},
    360: {428: "GENERAL AGGREGATE", 530: "2,000,000"},
    372: {428: "PRODUCTS - COMP/OP AGG", 530: "2,000,000"},
    394: {39: "AUTOMOBILE LIABILITY", 428: "COMBINED SINGLE LIMIT", 530: "3,000,000"},
    406: {
        22: "B",
        214: "AU-SYN-2002",
        337: "09/15/2026",
        384: "09/14/2027",
        428: "BODILY INJURY (Per person)",
    },
    418: {428: "BODILY INJURY (Per accident)"},
    455: {53: "UMBRELLA LIAB", 428: "EACH OCCURRENCE", 530: "5,000,000"},
    467: {
        22: "A",
        53: "EXCESS LIAB",
        214: "UM-SYN-4004",
        337: "10/01/2026",
        384: "10/02/2027",
        428: "AGGREGATE",
        530: "6,000,000",
    },
    490: {37: "WORKERS COMPENSATION"},
    505: {
        22: "B",
        201: "Y",
        214: "WC-SYN-3003",
        337: "08/01/2026",
        384: "07/31/2027",
        428: "E.L. EACH ACCIDENT",
        530: "500,000",
    },
    517: {428: "E.L. DISEASE - EA EMPLOYEE", 530: "500,000"},
    529: {428: "E.L. DISEASE - POLICY LIMIT", 530: "500,000"},
    575: {21: "DESCRIPTION OF OPERATIONS / LOCATIONS / VEHICLES"},
    590: {21: "Work at the example site."},
    659: {21: "CERTIFICATE HOLDER", 309: "CANCELLATION"},
    680: {316: "SHOULD ANY OF THE ABOVE"},
    690: {21: "Sample General Contractors Inc."},
    719: {310: "AUTHORIZED REPRESENTATIVE"},
}


def changed(top: int, texts: dict[int, str], page: Page = PAGE) -> Page:
    return page | {top: page.get(top, {}) | texts}


def lines_of(page: Page, *, number: int = 1, first: int = 1, scale: float = 1) -> list[Line]:
    """Return the page as recognized text, where every letter has the same width."""
    lines: list[Line] = []
    for index, (top, texts) in enumerate(sorted(page.items())):
        words: list[Word] = []
        for start, text in sorted(texts.items()):
            left = float(start)
            for word in text.split():
                box = (left, top, left + 4 * len(word), top + 8)
                words.append(Word(word, Box(*(scale * side for side in box))))
                left += 4 * len(word) + 3
        lines.append(Line(first + index, number, tuple(words)))
    return lines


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
UMBRELLA: dict[str, Any] = GENERAL | {
    "kind": "umbrella",
    "addl_insd": None,
    "policy_number": "UM-SYN-4004",
    "effective": "10/01/2026",
    "expiry": "10/02/2027",
    "each_occurrence": "5,000,000",
    "aggregate": "6,000,000",
}
WORKERS: dict[str, Any] = AUTO | {
    "kind": "workers",
    "subr_wvd": "Y",
    "policy_number": "WC-SYN-3003",
    "effective": "08/01/2026",
    "expiry": "07/31/2027",
    "each_occurrence": None,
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
