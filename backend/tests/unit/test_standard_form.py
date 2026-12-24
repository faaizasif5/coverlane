"""The industry's standard form prints dates and limits that belong to none of our fields.

The page here only has the few labels that the code looks for. It is not a copy of the form.
"""

from dataclasses import replace

import pytest
from test_extraction import Place, document, extract, place

from coverlane.domain.certificate import ExtractedField, FieldName, FieldStatus
from coverlane.domain.document import Box, Document, Line, Word

GL_EACH = FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT
GL_AGGREGATE = FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT
GL_NUMBER = FieldName.GENERAL_LIABILITY_POLICY_NUMBER
GL_EXPIRY = FieldName.GENERAL_LIABILITY_EXPIRY_DATE
AUTO_EXPIRY = FieldName.AUTO_LIABILITY_EXPIRY_DATE
AUTO_LIMIT = FieldName.AUTO_LIABILITY_LIMIT
UMBRELLA_NUMBER = FieldName.UMBRELLA_POLICY_NUMBER

FORM = [
    "DATE 06/01/2026",
    "TYPE OF INSURANCE ADDL SUBR POLICY NUMBER EFF EXP LIMITS",
    "GENERAL LIABILITY GL-100 07/01/2026 07/01/2027 EACH OCCURRENCE $1,000,000",
    "RENTED PREMISES (Ea occurrence) $300,000",
    "MED EXP $15,000",
    "PERSONAL INJURY $1,000,000",
    "GENERAL AGGREGATE $2,000,000",
    "AUTOMOBILE LIABILITY",
    "ANY AUTO CA-200 08/01/2026 08/01/2027",
    "COMBINED SINGLE LIMIT $3,000,000",
    "DESCRIPTION OF OPERATIONS / LOCATIONS / VEHICLES",
    "Work at the example site.",
    "CERTIFICATE HOLDER CANCELLATION",
    "Example Builders Inc.",
]
REMARK = 11
ANSWERS: dict[FieldName, list[Place]] = {
    GL_NUMBER: [place("GL-100", "GL-100", 3)],
    FieldName.GENERAL_LIABILITY_EFFECTIVE_DATE: [place("2026-07-01", "07/01/2026", 3)],
    GL_EXPIRY: [place("2027-07-01", "07/01/2027", 3)],
    GL_EACH: [place("1000000", "$1,000,000", 3)],
    GL_AGGREGATE: [place("2000000", "$2,000,000", 7)],
    FieldName.AUTO_LIABILITY_EFFECTIVE_DATE: [place("2026-08-01", "08/01/2026", 9)],
    AUTO_EXPIRY: [place("2027-08-01", "08/01/2027", 9)],
    AUTO_LIMIT: [place("3000000", "$3,000,000", 10)],
}


def form_with(remark: str) -> Document:
    return document(*FORM[:REMARK], remark, *FORM[REMARK + 1 :])


def test_what_the_form_always_prints_causes_no_doubt() -> None:
    fields = extract(document(*FORM), ANSWERS)

    assert {name for name in ANSWERS if fields[name].status is not FieldStatus.FOUND} == set()
    # The column headings are not a statement.
    assert fields[FieldName.ADDITIONAL_INSURED].status is FieldStatus.MISSING
    assert fields[FieldName.WAIVER_OF_SUBROGATION].status is FieldStatus.MISSING


@pytest.mark.parametrize("heading", [1, REMARK - 1])
def test_any_other_layout_keeps_the_strict_check(heading: int) -> None:
    lines = [*FORM[:heading], "DETAILS", *FORM[heading + 1 :]]

    assert extract(document(*lines), ANSWERS)[GL_EXPIRY].status is FieldStatus.UNCLEAR


@pytest.mark.parametrize(
    ("remark", "unclear"),
    [
        ("General liability ends 03/31/2027.", GL_EXPIRY),
        ("Automobile limit reduced to $500,000.", AUTO_LIMIT),
        ("Additional insured status applies.", FieldName.ADDITIONAL_INSURED),
        ("Certificate holder: general liability ends 03/31/2027.", GL_EXPIRY),
    ],
)
def test_a_contradiction_in_the_remarks_still_causes_doubt(remark: str, unclear: FieldName) -> None:
    assert extract(form_with(remark), ANSWERS)[unclear].status is FieldStatus.UNCLEAR


def test_remarks_that_start_with_the_holder_are_not_the_next_box() -> None:
    source = document(
        *FORM[:REMARK],
        "Certificate holder is named in the contract.",
        "General liability ends 03/31/2027.",
        *FORM[REMARK + 1 :],
    )

    assert extract(source, ANSWERS)[GL_EXPIRY].status is FieldStatus.UNCLEAR


def test_other_pages_are_searched_completely() -> None:
    form = document(*FORM)
    extra = document("General liability ends 03/31/2027.").lines[0]
    second_page = Line(len(form.lines) + 1, 2, extra.words)

    fields = extract(Document((*form.lines, second_page)), ANSWERS)

    assert fields[GL_EXPIRY].status is FieldStatus.UNCLEAR


def test_text_that_looks_like_the_next_box_does_not_end_the_remarks() -> None:
    source = document(
        *FORM[:REMARK],
        "Certificate holder:",
        "General liability ends 03/31/2027.",
        *FORM[REMARK + 1 :],
    )

    assert extract(source, ANSWERS)[GL_EXPIRY].status is FieldStatus.UNCLEAR


def test_a_policy_number_alone_is_not_the_heading_of_the_table() -> None:
    lines = [FORM[0], "POLICY NUMBER: GL-100", *FORM[2:]]

    assert extract(document(*lines), ANSWERS)[GL_EXPIRY].status is FieldStatus.UNCLEAR


UMBRELLA_ROW = "UMBRELLA UM-300 07/01/2026 07/01/2027 EACH OCCURRENCE $5,000,000"
OTHER_ROW = "PROFESSIONAL LIABILITY PL-400 09/01/2026 09/01/2027 $4,000,000"


@pytest.mark.parametrize(
    ("name", "answer"),
    [
        pytest.param(GL_AGGREGATE, place("15000", "$15,000", 5), id="no label nearby"),
        pytest.param(GL_EACH, place("300000", "$300,000", 4), id="rented premises"),
        pytest.param(GL_AGGREGATE, place("1000000", "$1,000,000", 6), id="personal injury"),
        pytest.param(GL_EACH, place("5000000", "$5,000,000", 11), id="limit of the umbrella"),
        pytest.param(GL_EXPIRY, place("2026-07-01", "07/01/2026", 3), id="effective date"),
        pytest.param(GL_EXPIRY, place("2027-08-01", "08/01/2027", 9), id="date of the auto policy"),
        pytest.param(GL_EXPIRY, place("2026-06-01", "06/01/2026", 1), id="issue date"),
        pytest.param(GL_NUMBER, place("CA-200", "CA-200", 9), id="number of the auto policy"),
        pytest.param(GL_NUMBER, place("PL-400", "PL-400", 12), id="number of another policy"),
    ],
)
def test_a_value_from_the_wrong_place_is_unclear(name: FieldName, answer: Place) -> None:
    source = document(*FORM[: REMARK - 1], UMBRELLA_ROW, OTHER_ROW, *FORM[REMARK - 1 :])
    assert extract(source, ANSWERS)[name].status is FieldStatus.FOUND

    assert extract(source, ANSWERS | {name: [answer]})[name].status is FieldStatus.UNCLEAR


def test_an_amount_can_be_beside_its_label() -> None:
    """Text in the same row of the form is often a little higher or lower."""
    source = document(*FORM[:2], "GENERAL LIABILITY", "GENERAL AGGREGATE", "$2,000,000", *FORM[10:])

    fields = extract(source, {GL_AGGREGATE: [place("2000000", "$2,000,000", 5)]})

    assert fields[GL_AGGREGATE].status is FieldStatus.FOUND


def test_a_policy_that_the_llm_skipped_is_unclear() -> None:
    answers = {name: places for name, places in ANSWERS.items() if "auto" not in name}

    fields = extract(document(*FORM), answers)

    assert fields[AUTO_EXPIRY].status is FieldStatus.UNCLEAR
    assert fields[AUTO_LIMIT].status is FieldStatus.UNCLEAR
    assert fields[FieldName.AUTO_LIABILITY_POLICY_NUMBER].status is FieldStatus.UNCLEAR
    # Its row does not say anything about the others.
    assert fields[GL_EXPIRY].status is FieldStatus.FOUND
    assert fields[UMBRELLA_NUMBER].status is FieldStatus.MISSING


@pytest.mark.parametrize(
    ("row", "status"),
    [
        ("Professional liability P-9 09/01/2026 09/01/2027", FieldStatus.MISSING),
        ("Contractor pollution P-9 09/01/2026 09/01/2027", FieldStatus.MISSING),
        ("Employers liability P-9 09/01/2026 09/01/2027", FieldStatus.UNCLEAR),
        ("Employer's liability P-9 09/01/2026 09/01/2027", FieldStatus.UNCLEAR),
    ],
)
def test_a_policy_of_another_kind_is_not_the_one_above_it(row: str, status: FieldStatus) -> None:
    source = document(*FORM[: REMARK - 1], "WORKERS COMPENSATION", row, *FORM[REMARK - 1 :])

    fields = extract(source, ANSWERS)

    assert fields[FieldName.WORKERS_COMPENSATION_EXPIRY_DATE].status is status


def test_a_policy_number_on_a_scan_goes_to_a_person() -> None:
    """Recognized text often has O for 0, or I for 1."""
    source = document(*FORM)

    assert extract(source, ANSWERS)[GL_NUMBER].status is FieldStatus.FOUND
    fields = extract(replace(source, scanned=True), ANSWERS)
    assert fields[GL_NUMBER] == ExtractedField(FieldStatus.UNCLEAR)
    assert fields[GL_EXPIRY].status is FieldStatus.FOUND
    # Nothing was read, so there is nothing to doubt.
    assert fields[UMBRELLA_NUMBER].status is FieldStatus.MISSING


def test_insurers_and_the_holder_on_a_scan_go_to_a_person() -> None:
    """Recognized text spoils their letters, or puts them beside another name."""
    source = document("INSURED Example Roofing LLC", "INSURER A : Acme Surety", *FORM)
    source_of = {
        FieldName.INSURED_NAME: [place("Example Roofing LLC", "Example Roofing LLC", 1)],
        FieldName.GENERAL_LIABILITY_INSURER: [place("Acme Surety", "Acme Surety", 2)],
        GL_NUMBER: [place("GL-100", "GL-100", 5)],
        FieldName.CERTIFICATE_HOLDER: [place("Example Builders Inc.", "Example Builders Inc.", 16)],
    }
    names = set(source_of) - {GL_NUMBER}

    fields = extract(source, source_of)
    assert {name for name in names if fields[name].status is FieldStatus.FOUND} == names
    fields = extract(replace(source, scanned=True), source_of)
    assert {name for name in names if fields[name].status is FieldStatus.UNCLEAR} == names - {
        FieldName.INSURED_NAME
    }


def test_a_policy_with_some_values_is_unclear_about_the_others() -> None:
    """Each row of the form has a number, dates and an insurer, so the LLM forgot them."""
    fields = extract(document(*FORM), ANSWERS)

    unclear = {name for name, field in fields.items() if field.status is FieldStatus.UNCLEAR}
    assert unclear == {
        # A certificate always names both companies.
        FieldName.INSURED_NAME,
        FieldName.CERTIFICATE_HOLDER,
        FieldName.GENERAL_LIABILITY_INSURER,
        FieldName.AUTO_LIABILITY_INSURER,
        FieldName.AUTO_LIABILITY_POLICY_NUMBER,
    }


def test_an_insurer_alone_is_not_a_policy() -> None:
    source = document("INSURER A: Acme Surety", *FORM)
    insurer = FieldName.UMBRELLA_INSURER

    fields = extract(source, {insurer: [place("Acme Surety", "Acme Surety", 1)]})

    assert fields[insurer].status is FieldStatus.UNCLEAR


FLAG = FieldName.ADDITIONAL_INSURED
WAIVER = FieldName.WAIVER_OF_SUBROGATION
ADDITIONAL_COLUMN = 200
WAIVER_COLUMN = 222


def form_with_columns(*marks: tuple[int, str, int]) -> Document:
    """Add the two columns, and a mark at a line and a distance from the left."""
    headings = [(2, "INSD", ADDITIONAL_COLUMN), (2, "WVD", WAIVER_COLUMN)]
    form = document(FORM[0], FORM[1].replace("ADDL SUBR ", ""), *FORM[2:])
    lines = [
        replace(
            line,
            words=line.words
            + tuple(
                Word(text, Box(left, line.number * 10, left + 5, line.number * 10 + 9))
                for number, text, left in (*headings, *marks)
                if number == line.number
            ),
        )
        for line in form.lines
    ]
    return Document(tuple(lines))


@pytest.mark.parametrize(("mark", "value"), [("X", True), ("Y", True), ("N", False)])
def test_a_mark_in_a_yes_no_column_is_an_answer(mark: str, value: bool) -> None:
    source = form_with_columns((3, mark, ADDITIONAL_COLUMN), (3, "Y", WAIVER_COLUMN))
    answer = "yes" if value else "no"

    fields = extract(source, {FLAG: [place(answer, mark, 3)], WAIVER: [place("yes", "Y", 3)]})

    assert (fields[FLAG].value, fields[WAIVER].value) == (value, True)
    evidence = fields[FLAG].evidence
    assert evidence is not None
    assert evidence.box.left == ADDITIONAL_COLUMN


@pytest.mark.parametrize(
    ("marks", "answer"),
    [
        pytest.param([(3, "X", WAIVER_COLUMN)], place("yes", "X", 3), id="the other column"),
        pytest.param([(3, "X", 150)], place("yes", "X", 3), id="no column"),
        pytest.param([(3, "N", ADDITIONAL_COLUMN)], place("yes", "N", 3), id="opposite answer"),
        pytest.param([(12, "X", ADDITIONAL_COLUMN)], place("yes", "X", 12), id="below the table"),
        pytest.param(
            [(3, "N", ADDITIONAL_COLUMN), (9, "Y", ADDITIONAL_COLUMN)],
            place("yes", "Y", 9),
            id="policies differ",
        ),
    ],
)
def test_a_doubtful_mark_is_unclear(marks: list[tuple[int, str, int]], answer: Place) -> None:
    assert extract(form_with_columns(*marks), {FLAG: [answer]})[FLAG].status is FieldStatus.UNCLEAR


def test_not_applicable_is_not_a_no() -> None:
    """The form prints "N / A" in this column for workers' compensation."""
    source = form_with_columns(
        (3, "Y", ADDITIONAL_COLUMN),
        (9, "N", ADDITIONAL_COLUMN),
        (9, "/", ADDITIONAL_COLUMN + 6),
        (9, "A", ADDITIONAL_COLUMN + 8),
    )

    assert extract(source, {FLAG: [place("yes", "Y", 3)]})[FLAG].value is True


def test_a_mark_that_the_llm_left_out_is_unclear() -> None:
    source = form_with_columns((3, "Y", ADDITIONAL_COLUMN))

    fields = extract(source, {GL_NUMBER: [place("GL-100", "GL-100", 3)]})

    assert fields[FLAG].status is FieldStatus.UNCLEAR
    assert fields[WAIVER].status is FieldStatus.MISSING


@pytest.mark.parametrize(
    ("name", "status"),
    [
        ("GENERAI LIABILITY 100", FieldStatus.UNCLEAR),
        ("PROFESSIONAL LIABILITY 100", FieldStatus.FOUND),
    ],
)
def test_a_mark_beside_a_misread_policy_is_not_ignored(name: str, status: FieldStatus) -> None:
    source = form_with_columns((3, "N", ADDITIONAL_COLUMN), (9, "Y", ADDITIONAL_COLUMN))
    row = source.lines[2]
    words = tuple(Word(text, word.box) for text, word in zip(name.split(), row.words, strict=False))
    lines = [*source.lines]
    lines[2] = replace(row, words=words + row.words[3:])

    fields = extract(Document(tuple(lines)), {FLAG: [place("yes", "Y", 9)]})

    assert fields[FLAG].status is status


LETTERS = [
    "INSURER A : Acme Surety",
    "INSURER B : Example Mutual",
]


@pytest.mark.parametrize(
    ("company", "line", "status"),
    [
        ("Acme Surety", 1, FieldStatus.FOUND),
        ("Example Mutual", 2, FieldStatus.UNCLEAR),
    ],
)
def test_an_insurer_must_have_the_letter_of_its_policy(
    company: str, line: int, status: FieldStatus
) -> None:
    source = document(*LETTERS, *FORM[:2], f"A {FORM[2]}", *FORM[3:])
    insurer = FieldName.GENERAL_LIABILITY_INSURER

    fields = extract(
        source,
        {insurer: [place(company, company, line)], GL_NUMBER: [place("GL-100", "GL-100", 5)]},
    )

    assert fields[insurer].status is status


def test_the_letter_can_be_on_another_line_of_the_policy() -> None:
    """Recognized text often splits one row into several lines."""
    source = document(
        *LETTERS,
        FORM[1],
        "A COMMERCIAL GENERAL LIABILITY",
        "GL-100 07/01/2026 07/01/2027 EACH OCCURRENCE $1,000,000",
        *FORM[3:],
    )
    insurer = FieldName.GENERAL_LIABILITY_INSURER

    fields = extract(
        source,
        {
            insurer: [place("Example Mutual", "Example Mutual", 2)],
            GL_NUMBER: [place("GL-100", "GL-100", 5)],
        },
    )

    assert fields[insurer].status is FieldStatus.UNCLEAR


def test_the_nearest_letter_belongs_to_the_company() -> None:
    """A company is often a little above or below its letter, on a line of its own."""
    form = document("INSURER A :", "Acme Surety", "INSURER B :", FORM[1], f"B {FORM[2]}", *FORM[3:])
    moved = [replace(word, box=replace(word.box, top=12)) for word in form.lines[1].words]
    lines = (form.lines[0], replace(form.lines[1], words=tuple(moved)), *form.lines[2:])
    insurer = FieldName.GENERAL_LIABILITY_INSURER

    fields = extract(
        Document(lines),
        {
            insurer: [place("Acme Surety", "Acme Surety", 2)],
            GL_NUMBER: [place("GL-100", "GL-100", 5)],
        },
    )

    assert fields[insurer].status is FieldStatus.UNCLEAR
