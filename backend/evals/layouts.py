"""Draws synthetic certificates in five layouts of our own, and records where each value went."""

# reportlab leaves some of its own types incomplete.
# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from io import BytesIO

from reportlab.lib.pagesizes import letter
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from coverlane.domain.certificate import FieldName

Box = tuple[float, float, float, float]

_PAGE_HEIGHT = letter[1]
_FONT = "Helvetica"
_FONT_SIZE = 9


@dataclass(frozen=True)
class Policy:
    insurer: str
    number: str
    effective: date
    expires: date
    limit: int | None = None
    aggregate: int | None = None


@dataclass(frozen=True)
class Certificate:
    insured: str
    holder: str
    general_liability: Policy | None = None
    auto_liability: Policy | None = None
    workers_compensation: Policy | None = None
    umbrella: Policy | None = None
    additional_insured: bool | None = None
    waiver_of_subrogation: bool | None = None
    remarks: tuple[str, ...] = ()

    def policies(self) -> list[tuple[str, Policy]]:
        """The policies it lists, each with the start of its field names."""
        candidates = {
            "general_liability": self.general_liability,
            "auto_liability": self.auto_liability,
            "workers_compensation": self.workers_compensation,
            "umbrella": self.umbrella,
        }
        return [(name, policy) for name, policy in candidates.items() if policy]


@dataclass(frozen=True)
class Placement:
    """Where a value was drawn, in points from the top left of its page."""

    page: int
    box: Box
    text: str


@dataclass
class Page:
    """A PDF being drawn, with the position of every value so far."""

    placements: dict[FieldName, Placement] = field(default_factory=dict[FieldName, Placement])
    _buffer: BytesIO = field(default_factory=BytesIO)
    _number: int = 1

    def __post_init__(self) -> None:
        # No timestamp and no compression, so every machine makes exactly the same file.
        self._canvas = Canvas(self._buffer, pagesize=letter, invariant=True, pageCompression=0)
        self._start_page()

    def write(self, x: float, top: float, text: str, values: dict[str, str] | None = None) -> None:
        """Draw one line of text. `values` maps a field to the part of the text that holds it."""
        self._canvas.drawString(x, _PAGE_HEIGHT - top - _FONT_SIZE, text)
        for name, value in (values or {}).items():
            left = x + stringWidth(text[: text.index(value)], _FONT, _FONT_SIZE)
            right = left + stringWidth(value, _FONT, _FONT_SIZE)
            box = (round(left, 1), top, round(right, 1), top + _FONT_SIZE)
            self.placements[FieldName(name)] = Placement(self._number, box, value)

    def next_page(self) -> None:
        self._canvas.showPage()
        self._number += 1
        self._start_page()

    def finish(self) -> bytes:
        self._canvas.showPage()
        self._canvas.save()
        return self._buffer.getvalue()

    def _start_page(self) -> None:
        self._canvas.setFont(_FONT, _FONT_SIZE)
        self.write(40, 30, "SYNTHETIC SAMPLE - NOT A REAL CERTIFICATE")


Layout = Callable[[Page, Certificate], None]


def table(page: Page, certificate: Certificate) -> None:
    """One table of policies. Each row names its insurer by a letter."""
    titles = {
        "general_liability": "General liability",
        "auto_liability": "Automobile liability",
        "workers_compensation": "Workers' compensation",
        "umbrella": "Umbrella",
    }
    page.write(40, 50, "Certificate of Insurance")
    page.write(40, 80, "INSURED")
    page.write(40, 94, certificate.insured, {"insured_name": certificate.insured})
    page.write(40, 108, "12 Sample Street, Testville")
    page.write(320, 80, "INSURERS AFFORDING COVERAGE")
    columns = {40: "INSR", 70: "COVERAGE", 180: "POLICY NUMBER", 280: "EFFECTIVE", 345: "EXPIRES"}
    for x, heading in {**columns, 410: "LIMITS"}.items():
        page.write(x, 170, heading)

    top = 190
    for index, (name, policy) in enumerate(certificate.policies()):
        code = "ABCD"[index]
        insurer = f"Insurer {code}: {policy.insurer}"
        page.write(320, 94 + 14 * index, insurer, {f"{name}_insurer": policy.insurer})
        effective, expires = f"{policy.effective:%m/%d/%Y}", f"{policy.expires:%m/%d/%Y}"
        page.write(40, top, code)
        page.write(70, top, titles[name])
        page.write(180, top, policy.number, {f"{name}_policy_number": policy.number})
        page.write(280, top, effective, {f"{name}_effective_date": effective})
        page.write(345, top, expires, {f"{name}_expiry_date": expires})
        if policy.limit is None:
            page.write(410, top, "Statutory limits")
        else:
            limit = f"${policy.limit:,}"
            label = "Combined single limit" if name == "auto_liability" else "Each occurrence"
            page.write(410, top, f"{label} {limit}", {_limit_field(name): limit})
        if policy.aggregate is not None:
            aggregate = f"${policy.aggregate:,}"
            field_name = f"{name}_aggregate_limit"
            page.write(410, top + 14, f"General aggregate {aggregate}", {field_name: aggregate})
        top += 40

    _write_flags(page, certificate, top + 20, "Additional insured: {}", "Waiver of subrogation: {}")
    for index, remark in enumerate(certificate.remarks):
        page.write(40, top + 50 + 14 * index, remark)
    page.write(40, top + 120, "CERTIFICATE HOLDER")
    page.write(40, top + 134, certificate.holder, {"certificate_holder": certificate.holder})


def cards(page: Page, certificate: Certificate) -> None:
    """One block of labeled values per policy, two blocks side by side."""
    titles = {
        "general_liability": "COMMERCIAL GENERAL LIABILITY",
        "auto_liability": "BUSINESS AUTO",
        "workers_compensation": "WORKERS COMPENSATION AND EMPLOYERS LIABILITY",
        "umbrella": "UMBRELLA / EXCESS",
    }
    page.write(40, 50, "Evidence of coverage")
    holder = f"Issued to: {certificate.holder}"
    page.write(40, 80, holder, {"certificate_holder": certificate.holder})
    insured = f"Named insured: {certificate.insured}"
    page.write(40, 94, insured, {"insured_name": certificate.insured})

    for index, (name, policy) in enumerate(certificate.policies()):
        x, top = 40 + 280 * (index % 2), 130 + 120 * (index // 2)
        effective, expires = _long_date(policy.effective), _long_date(policy.expires)
        lines = [
            ("Carrier", policy.insurer, f"{name}_insurer"),
            ("Policy no.", policy.number, f"{name}_policy_number"),
            ("From", effective, f"{name}_effective_date"),
            ("To", expires, f"{name}_expiry_date"),
        ]
        if policy.limit is not None:
            lines.append(("Limit per occurrence", f"USD {policy.limit:,}", _limit_field(name)))
        if policy.aggregate is not None:
            aggregate = f"USD {policy.aggregate:,}"
            lines.append(("Aggregate", aggregate, f"{name}_aggregate_limit"))
        page.write(x, top, titles[name])
        for offset, (label, value, field_name) in enumerate(lines, start=1):
            page.write(x, top + 14 * offset, f"{label}: {value}", {field_name: value})

    _write_flags(
        page, certificate, 390, "Holder is additional insured? {}", "Subrogation waived? {}"
    )
    for index, remark in enumerate(certificate.remarks):
        page.write(40, 420 + 14 * index, remark)


def two_pages(page: Page, certificate: Certificate) -> None:
    """Abbreviated headings, plain numbers, and the last details on a second page."""
    titles = {
        "general_liability": "GL",
        "auto_liability": "AUTO",
        "workers_compensation": "WC",
        "umbrella": "UMB",
    }
    page.write(40, 50, "COI SUMMARY")
    insured = f"Insd {certificate.insured}"
    page.write(40, 80, insured, {"insured_name": certificate.insured})

    top = 110
    for name, policy in certificate.policies():
        heading = f"{titles[name]} - {policy.insurer}"
        page.write(40, top, heading, {f"{name}_insurer": policy.insurer})
        effective, expires = policy.effective.isoformat(), policy.expires.isoformat()
        dates = {f"{name}_effective_date": effective, f"{name}_expiry_date": expires}
        number = {f"{name}_policy_number": policy.number}
        text = f"Pol {policy.number} eff {effective} exp {expires}"
        page.write(60, top + 14, text, number | dates)
        if policy.limit is not None:
            limit = f"{policy.limit:,}"
            label = "CSL" if name == "auto_liability" else "Each occ"
            page.write(60, top + 28, f"{label} {limit}", {_limit_field(name): limit})
        if policy.aggregate is not None:
            aggregate = f"{policy.aggregate:,}"
            field_name = f"{name}_aggregate_limit"
            page.write(200, top + 28, f"Gen agg {aggregate}", {field_name: aggregate})
        top += 56

    page.next_page()
    _write_flags(page, certificate, 60, "Addl insd {}", "Subr wvd {}")
    for index, remark in enumerate(certificate.remarks):
        page.write(40, 90 + 14 * index, remark)
    holder = f"Holder {certificate.holder}"
    page.write(40, 160, holder, {"certificate_holder": certificate.holder})


def grid(page: Page, certificate: Certificate) -> None:
    """One column per policy, so every line holds a value of each policy."""
    titles = {
        "general_liability": "GL",
        "auto_liability": "AUTO",
        "workers_compensation": "WC / EL",
        "umbrella": "UMB",
    }
    page.write(40, 50, "COVERAGE GRID")
    page.write(40, 74, "Insd")
    page.write(110, 74, certificate.insured, {"insured_name": certificate.insured})
    page.write(40, 88, "Cert holder")
    page.write(110, 88, certificate.holder, {"certificate_holder": certificate.holder})
    rows = ["Line", "Carrier", "Pol #", "Eff", "Exp", "Occ / CSL", "Gen agg"]
    for index, label in enumerate(rows):
        page.write(40, 120 + 16 * index, label)

    for index, (name, policy) in enumerate(certificate.policies()):
        effective, expires = f"{policy.effective:%m/%d/%Y}", f"{policy.expires:%m/%d/%Y}"
        cells = [
            (titles[name], None),
            (policy.insurer, f"{name}_insurer"),
            (policy.number, f"{name}_policy_number"),
            (effective, f"{name}_effective_date"),
            (expires, f"{name}_expiry_date"),
            ("Stat" if policy.limit is None else f"{policy.limit:,}", _limit_field(name)),
            (
                "-" if policy.aggregate is None else f"{policy.aggregate:,}",
                f"{name}_aggregate_limit",
            ),
        ]
        for row, (text, field_name) in enumerate(cells):
            is_value = field_name is not None and text not in ("Stat", "-")
            values = {field_name: text} if field_name and is_value else None
            page.write(110 + 122 * index, 120 + 16 * row, text, values)

    _write_flags(page, certificate, 250, "Addl insd: {}", "Subr wvd: {}", ("Y", "N"))
    for index, remark in enumerate(certificate.remarks):
        page.write(40, 280 + 14 * index, remark)


def prose(page: Page, certificate: Certificate) -> None:
    """A letter that states every value in a sentence.

    No name or number comes before a comma or period, because the checks would keep it.
    """
    titles = {
        "general_liability": "general liability",
        "auto_liability": "automobile liability",
        "workers_compensation": "workers compensation",
        "umbrella": "umbrella liability",
    }
    page.write(40, 60, f"To {certificate.holder}", {"certificate_holder": certificate.holder})
    text = f"We confirm that {certificate.insured} holds the insurance described in this letter."
    page.write(40, 84, text, {"insured_name": certificate.insured})

    top = 112
    for name, policy in certificate.policies():
        text = f"Policy {policy.number} from {policy.insurer} provides {titles[name]}."
        page.write(
            40,
            top,
            text,
            {f"{name}_insurer": policy.insurer, f"{name}_policy_number": policy.number},
        )
        effective, expires = _full_date(policy.effective), _full_date(policy.expires)
        dates = {f"{name}_effective_date": effective, f"{name}_expiry_date": expires}
        page.write(40, top + 14, f"It started on {effective} and ends on {expires}.", dates)
        if policy.limit is not None:
            limit = f"${policy.limit:,}"
            text, limits = f"It pays up to {limit} for each occurrence", {_limit_field(name): limit}
            if policy.aggregate is not None:
                aggregate = f"${policy.aggregate:,}"
                text += f" and {aggregate} in total"
                limits[f"{name}_aggregate_limit"] = aggregate
            page.write(40, top + 28, f"{text}.", limits)
        top += 56

    _write_flags(
        page, certificate, top + 10, "Holder is an additional insured: {}", "Subrogation waived: {}"
    )
    for index, remark in enumerate(certificate.remarks):
        page.write(40, top + 40 + 14 * index, remark)


LAYOUTS: dict[str, Layout] = {
    "table": table,
    "cards": cards,
    "two_pages": two_pages,
    "grid": grid,
    "prose": prose,
}


def _limit_field(policy_name: str) -> str:
    if policy_name == "general_liability":
        return "general_liability_each_occurrence_limit"
    return f"{policy_name}_limit"


def _long_date(day: date) -> str:
    return f"{day:%b} {day.day}, {day.year}"


def _full_date(day: date) -> str:
    return f"{day:%B} {day.day}, {day.year}"


def _write_flags(
    page: Page,
    certificate: Certificate,
    top: float,
    additional_insured: str,
    waiver: str,
    answers: tuple[str, str] = ("Yes", "No"),
) -> None:
    flags = [
        (40, additional_insured, certificate.additional_insured, "additional_insured"),
        (320, waiver, certificate.waiver_of_subrogation, "waiver_of_subrogation"),
    ]
    for x, label, answer, field_name in flags:
        if answer is not None:
            text = label.format(answers[0] if answer else answers[1])
            page.write(x, top, text, {field_name: text})
