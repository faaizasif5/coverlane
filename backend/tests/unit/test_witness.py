"""A value from the picture counts as read only if the text behind it fits, in the right place."""

from dataclasses import replace
from datetime import date

import pytest

from coverlane.application.boxes import Boxes
from coverlane.application.policies import POLICIES
from coverlane.application.witness import compare
from coverlane.domain.certificate import ExtractedField, FieldName, FieldStatus, Reading
from coverlane.domain.document import Box, Document, Line
from tests.scans import (
    AUTO,
    FORM_PAGE,
    GENERAL,
    PAGE,
    UMBRELLA,
    WORKERS,
    Page,
    boxes,
    changed,
    lines_of,
)

FOUND, UNCONFIRMED = FieldStatus.FOUND, FieldStatus.UNCONFIRMED
MISSING, UNCLEAR = FieldStatus.MISSING, FieldStatus.UNCLEAR
GL_INSURER = FieldName.GENERAL_LIABILITY_INSURER
GL_NUMBER = FieldName.GENERAL_LIABILITY_POLICY_NUMBER
GL_STARTS = FieldName.GENERAL_LIABILITY_EFFECTIVE_DATE
GL_ENDS = FieldName.GENERAL_LIABILITY_EXPIRY_DATE
GL_EACH = FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT
GL_AGGREGATE = FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT
AUTO_INSURER = FieldName.AUTO_LIABILITY_INSURER
AUTO_NUMBER = FieldName.AUTO_LIABILITY_POLICY_NUMBER
AUTO_LIMIT = FieldName.AUTO_LIABILITY_LIMIT
AUTO_ENDS = FieldName.AUTO_LIABILITY_EXPIRY_DATE
UMBRELLA_LIMIT = FieldName.UMBRELLA_LIMIT
WORKERS_NUMBER = FieldName.WORKERS_COMPENSATION_POLICY_NUMBER
ADDITIONAL = FieldName.ADDITIONAL_INSURED
WAIVER = FieldName.WAIVER_OF_SUBROGATION


def document(page: Page, *others: Page, scale: float = 1) -> Document:
    lines: list[Line] = []
    for number, each in enumerate((page, *others), start=1):
        lines += lines_of(each, number=number, first=len(lines) + 1, scale=scale)
    widths = (612 * scale,) * (1 + len(others))
    return Document(tuple(lines), scanned=True, page_widths=widths)


def fields(
    copied: Boxes | None = None, page: Page = PAGE, *others: Page, scale: float = 1
) -> dict[FieldName, ExtractedField]:
    return reading(copied, page, *others, scale=scale).fields


def reading(
    copied: Boxes | None = None, page: Page = PAGE, *others: Page, scale: float = 1
) -> Reading:
    return compare(copied or boxes(), document(page, *others, scale=scale), 1)


def test_what_the_picture_and_the_text_agree_on_is_found_with_its_place() -> None:
    result = fields()

    stated = {name: field.value for name, field in result.items() if field.status is FOUND}
    assert stated == {
        FieldName.INSURED_NAME: "Northwind Example Roofing LLC",
        FieldName.CERTIFICATE_HOLDER: "Sample General Contractors Inc.",
        GL_INSURER: "Example Mutual Insurance Co.",
        GL_NUMBER: "GL-SYN-1001",
        GL_STARTS: date(2026, 7, 1),
        GL_ENDS: date(2027, 6, 30),
        GL_EACH: 1_000_000,
        GL_AGGREGATE: 2_000_000,
        AUTO_INSURER: "Placeholder Casualty",
        AUTO_NUMBER: "AU-SYN-2002",
        FieldName.AUTO_LIABILITY_EFFECTIVE_DATE: date(2026, 9, 15),
        AUTO_ENDS: date(2027, 9, 14),
        AUTO_LIMIT: 3_000_000,
        ADDITIONAL: True,
    }
    evidence = result[GL_ENDS].evidence
    assert evidence
    assert (evidence.page, evidence.quote, evidence.box) == (
        1,
        "06/30/2027",
        Box(390, 304, 430, 312),
    )
    assert {field.status for field in result.values()} == {FOUND, MISSING}


@pytest.mark.parametrize(
    "text",
    [
        pytest.param({340: "O7/0l/2026"}, id="0 and 1"),
        pytest.param({340: "07I01I2026"}, id="slashes"),
        pytest.param({340: "7/1/26"}, id="short"),
    ],
)
def test_a_date_may_have_the_usual_mistakes_of_text_recognition(text: dict[int, str]) -> None:
    field = fields(page=changed(304, text))[GL_STARTS]

    assert (field.status, field.value) == (FOUND, date(2026, 7, 1))


@pytest.mark.parametrize(
    ("name", "page"),
    [
        pytest.param(GL_NUMBER, changed(304, {250: "GL-SYN-1O01"}), id="number"),
        pytest.param(GL_ENDS, changed(304, {390: "06/30/2028"}), id="date"),
        pytest.param(GL_AGGREGATE, changed(316, {540: "$ 3,000,000"}), id="limit"),
        pytest.param(
            FieldName.INSURED_NAME, changed(192, {40: "Northwind Example Rooting LLC"}), id="name"
        ),
        pytest.param(
            FieldName.INSURED_NAME,
            changed(192, {40: "Northwind Example Roofing LLC West"}),
            id="a longer name",
        ),
    ],
)
def test_a_value_that_the_text_does_not_have_is_for_a_person(name: FieldName, page: Page) -> None:
    expected = fields()[name].value

    field = fields(page=page)[name]

    assert (field.status, field.value) == (UNCONFIRMED, expected)


def test_a_large_page_is_compared_like_a_usual_one() -> None:
    """All distances grow with the page. Otherwise parts of a name or row would count as whole."""
    longer = changed(192, {40: "Northwind Example Roofing LLC West"})
    usual, large = fields(page=longer), fields(page=longer, scale=1700 / 612)

    assert large[FieldName.INSURED_NAME].status is UNCONFIRMED
    assert {name: (field.status, field.value) for name, field in large.items()} == {
        name: (field.status, field.value) for name, field in usual.items()
    }


def test_a_date_at_the_end_of_time_is_no_problem() -> None:
    """Some systems print it for a policy without an end."""
    copied = boxes(GENERAL | {"expiry": "12/31/9999"}, AUTO)

    result = fields(copied, changed(304, {390: "I2/3I/9999"}))

    assert (result[GL_ENDS].status, result[GL_ENDS].value) == (FOUND, date(9999, 12, 31))


@pytest.mark.parametrize("text", ["07/01/26", "07-01-26", "07-01-2026", "7-1-26"])
def test_a_date_can_have_two_digits_or_dashes(text: str) -> None:
    copied = boxes(GENERAL | {"effective": text}, AUTO)

    field = fields(copied, changed(304, {340: text}))[GL_STARTS]

    assert (field.status, field.value) == (FOUND, date(2026, 7, 1))


@pytest.mark.parametrize("year", ["2026", "26"])
def test_dates_with_the_same_strokes_are_not_the_same(year: str) -> None:
    page = changed(304, {340: f"1/11/{year}"})

    field = fields(boxes(GENERAL | {"effective": "11/1/2026"}, AUTO), page)[GL_STARTS]

    assert field.status is UNCONFIRMED


@pytest.mark.parametrize(
    ("printed", "expected"),
    [
        ("$1,000,000.00", (FOUND, 1_000_000)),
        ("1,000,000 CSL", (FOUND, 1_000_000)),
        ("25,000/50,000", (UNCLEAR, None)),
        ("$1M", (UNCLEAR, None)),
        ("$ 500,000 00", (UNCLEAR, None)),
        ("100,000 300,000", (UNCLEAR, None)),
    ],
)
def test_a_limit_is_one_whole_amount(
    printed: str, expected: tuple[FieldStatus, int | None]
) -> None:
    copied = boxes(GENERAL, AUTO | {"each_occurrence": printed})

    field = fields(copied, changed(352, {540: printed}))[AUTO_LIMIT]

    assert (field.status, field.value) == expected


def test_another_certificate_in_the_file_leaves_its_differences_to_a_person() -> None:
    result = fields(None, PAGE, changed(304, {390: "03/31/2027"}))

    assert result[GL_ENDS].status is UNCONFIRMED


def test_a_misread_number_shows_what_the_text_has() -> None:
    evidence = fields(page=changed(304, {250: "GL-SYN-1O01"}))[GL_NUMBER].evidence

    assert evidence
    assert evidence.quote == "GL-SYN-1O01"


def test_a_value_from_another_policy_is_not_found() -> None:
    mixed = GENERAL | {"expiry": "09/14/2027", "aggregate": "3000000"}

    result = fields(boxes(mixed, AUTO))

    assert result[GL_ENDS].status is UNCONFIRMED
    assert result[GL_AGGREGATE].status is UNCONFIRMED


# Scanners often save pages of 1700 by 2200 points.
@pytest.mark.parametrize("scale", [1, 1700 / 612])
def test_rows_with_the_wrong_kind_are_not_found(scale: float) -> None:
    """The model copied everything correctly, but took one policy for the other."""
    swapped = boxes(GENERAL | {"kind": "auto"}, AUTO | {"kind": "general"})

    result = fields(swapped, scale=scale)

    assert result[GL_NUMBER].value == "AU-SYN-2002"
    for name in (GL_NUMBER, GL_ENDS, GL_INSURER, AUTO_NUMBER, AUTO_ENDS, AUTO_INSURER):
        assert result[name].status is UNCONFIRMED


@pytest.mark.parametrize("text", ["$ 3 000.000", "S 3,OOO,000", "3 000 000", "$3,000,000.00"])
def test_a_limit_may_have_the_usual_mistakes_of_text_recognition(text: str) -> None:
    assert fields(page=changed(352, {540: text}))[AUTO_LIMIT].status is FOUND


# A scanner that misses the edge of the page cuts off the right side of the limits.
@pytest.mark.parametrize(
    "left", ["$ 500,", "$ 500", "500 ,", "$1,000,", "1,000", "$ 25,000,", "25,000, |"]
)
@pytest.mark.parametrize(("page", "top", "place"), [(PAGE, 280, 540), (FORM_PAGE, 312, 530)])
def test_a_limit_that_can_be_cut_off_is_for_a_person(
    page: Page, top: int, place: int, left: str
) -> None:
    copied = boxes(GENERAL | {"each_occurrence": left}, AUTO)

    result = fields(copied, changed(top, {place: left}, page))

    assert result[GL_EACH].status is UNCONFIRMED
    evidence = result[GL_EACH].evidence
    assert evidence
    assert evidence.quote in left
    # The other limits are not in doubt.
    assert result[GL_AGGREGATE].status is result[AUTO_LIMIT].status is FOUND


@pytest.mark.parametrize("text", ["$ 10,000", "300,000", "1,000,000.", "1,000,000 |"])
def test_a_limit_with_all_its_digits_is_found(text: str) -> None:
    copied = boxes(GENERAL, AUTO | {"each_occurrence": text})

    assert fields(copied, changed(352, {540: text}))[AUTO_LIMIT].status is FOUND


def test_a_remark_about_one_policy_does_not_mean_another() -> None:
    result = fields(page=changed(540, {40: "The general liability deductible is $50,000."}))

    assert result[WORKERS_NUMBER].status is MISSING


def test_amounts_are_not_joined_in_the_text() -> None:
    page = changed(352, {540: "$ 500,000 00"})

    field = fields(boxes(GENERAL, AUTO | {"each_occurrence": "50000000"}), page)[AUTO_LIMIT]

    assert field.status is UNCONFIRMED


@pytest.mark.parametrize("name", ["PROFESSIONAL LIABILITY", "POLLUTION", "CYBER"])
def test_a_policy_that_we_do_not_check_does_not_become_ours(name: str) -> None:
    row = {
        30: "B",
        60: name,
        250: "PL-SYN-4",
        340: "01/02/2026",
        390: "01/03/2027",
    }
    wrong = AUTO | {"kind": "umbrella", "policy_number": "PL-SYN-4", "effective": "01/02/2026"}

    result = fields(boxes(GENERAL, AUTO, wrong | {"expiry": "01/03/2027"}), changed(490, row))

    assert result[FieldName.UMBRELLA_POLICY_NUMBER].status is UNCONFIRMED
    assert result[FieldName.UMBRELLA_EXPIRY_DATE].status is UNCONFIRMED


@pytest.mark.parametrize("effective", ["07/01/2026", None])
def test_the_effective_date_does_not_confirm_the_expiry(effective: str | None) -> None:
    copied = GENERAL | {"effective": effective, "expiry": "07/01/2026"}

    assert fields(boxes(copied, AUTO))[GL_ENDS].status is UNCONFIRMED


def test_a_second_policy_that_the_model_skipped_is_noticed() -> None:
    page = changed(328, {30: "B", 250: "GL-SYN-5005", 340: "01/02/2025", 390: "01/01/2026"})

    result = fields(page=page)

    assert result[GL_NUMBER].status is result[GL_ENDS].status is UNCONFIRMED
    assert result[AUTO_ENDS].status is FOUND


@pytest.mark.parametrize(
    ("name", "copied"),
    [
        pytest.param(
            FieldName.INSURED_NAME, {"insured": "Sample General Contractors Inc."}, id="holder"
        ),
        pytest.param(FieldName.INSURED_NAME, {"insured": "Harbor Example Agency"}, id="producer"),
        pytest.param(
            FieldName.CERTIFICATE_HOLDER,
            {"certificate_holder": "Northwind Example Roofing LLC"},
            id="insured",
        ),
    ],
)
def test_a_name_from_another_box_is_not_found(name: FieldName, copied: dict[str, str]) -> None:
    assert fields(boxes(**copied))[name].status is UNCONFIRMED


def test_the_limit_beside_another_label_does_not_confirm_the_aggregate() -> None:
    page = changed(304, {60: "GEN'L AGGREGATE LIMIT APPLIES PER:"})

    field = fields(boxes(GENERAL | {"aggregate": "1000000"}, AUTO), page)[GL_AGGREGATE]

    assert field.status is UNCONFIRMED


def test_swapped_dates_are_not_found() -> None:
    swapped = GENERAL | {"effective": "06/30/2027", "expiry": "07/01/2026"}

    result = fields(boxes(swapped, AUTO))

    assert {result[GL_STARTS].status, result[GL_ENDS].status} == {UNCONFIRMED}


def test_an_amount_beside_a_limit_that_we_do_not_check_is_not_found() -> None:
    wrong = GENERAL | {"each_occurrence": "300000"}

    assert fields(boxes(wrong, AUTO))[GL_EACH].status is UNCONFIRMED


def test_the_same_label_means_the_umbrella_below_the_other_limits() -> None:
    umbrella = AUTO | {"kind": "umbrella", "policy_number": None, "each_occurrence": "5000000"}

    result = fields(boxes(GENERAL, AUTO, umbrella))

    assert (result[UMBRELLA_LIMIT].status, result[UMBRELLA_LIMIT].value) == (FOUND, 5_000_000)
    assert result[GL_EACH].value == 1_000_000


def test_our_code_gives_each_policy_the_company_of_its_letter() -> None:
    result = fields(boxes(GENERAL | {"letter": "B"}, AUTO))

    # The text has an A beside the policy, so nothing confirms the B.
    assert result[GL_INSURER].value == "Placeholder Casualty"
    assert result[GL_INSURER].status is UNCONFIRMED


@pytest.mark.parametrize("letter", ["F", None, "A, B"])
def test_an_unknown_letter_leaves_the_insurer_to_a_person(letter: str | None) -> None:
    assert fields(boxes(GENERAL | {"letter": letter}, AUTO))[GL_INSURER].status is UNCLEAR


def test_two_policies_of_one_kind_leave_what_differs_to_a_person() -> None:
    second = GENERAL | {"letter": "B", "policy_number": "GL-SYN-9009"}

    result = fields(boxes(GENERAL, second, AUTO))

    assert result[GL_NUMBER].status is result[GL_INSURER].status is UNCLEAR
    assert result[GL_EACH].status is FOUND


def test_the_limit_of_one_policy_does_not_speak_for_a_second_one() -> None:
    second = GENERAL | {"policy_number": "GL-SYN-9009", "each_occurrence": None}

    result = fields(boxes(GENERAL, second, AUTO))

    assert result[GL_EACH].status is UNCONFIRMED
    # Both rows state this one.
    assert result[GL_AGGREGATE].status is FOUND


def test_policies_that_share_a_number_keep_their_own_dates() -> None:
    page = changed(366, {250: "GL-SYN-1001"})

    result = fields(boxes(GENERAL, AUTO | {"policy_number": "GL-SYN-1001"}), page)

    assert (result[GL_ENDS].status, result[GL_ENDS].value) == (FOUND, date(2027, 6, 30))
    assert (result[AUTO_ENDS].status, result[AUTO_ENDS].value) == (FOUND, date(2027, 9, 14))


@pytest.mark.parametrize("page", ["same", "next"])
def test_a_contradiction_in_free_text_is_for_a_person(page: str) -> None:
    remark = {40: "General liability ends 03/31/2027."}
    result = (
        fields(page=changed(540, remark)) if page == "same" else fields(None, PAGE, {100: remark})
    )

    assert result[GL_ENDS].status is UNCONFIRMED
    assert result[AUTO_ENDS].status is FOUND


def test_a_policy_that_the_model_skipped_is_not_called_missing() -> None:
    page = changed(452, {250: "WC-SYN-3003", 340: "08/01/2026", 390: "07/31/2027"})

    assert fields()[WORKERS_NUMBER].status is MISSING
    assert fields(page=page)[WORKERS_NUMBER].status is UNCLEAR


EMPLOYERS = {60: "AND EMPLOYERS' LIABILITY", 250: "WC-12-34-5678"}


def test_the_second_line_of_a_name_belongs_to_the_same_policy() -> None:
    dates = {340: "08/01/2026", 390: "07/31/2027"}
    umbrella = AUTO | {"kind": "umbrella", "policy_number": "WC-12-34-5678"}

    skipped = fields(page=changed(452, EMPLOYERS | dates))
    wrong = fields(boxes(GENERAL, AUTO, umbrella), changed(452, EMPLOYERS | dates))

    assert skipped[WORKERS_NUMBER].status is UNCLEAR
    assert wrong[FieldName.UMBRELLA_POLICY_NUMBER].status is UNCONFIRMED


def test_a_number_like_a_date_does_not_make_the_effective_date_an_expiry() -> None:
    copied = AUTO | {
        "kind": "workers",
        "policy_number": "WC-12-34-5678",
        "effective": None,
        "expiry": "08/01/2026",
    }

    result = fields(boxes(GENERAL, AUTO, copied), changed(452, EMPLOYERS | {340: "08/01/2026"}))

    assert result[FieldName.WORKERS_COMPENSATION_EXPIRY_DATE].status is UNCONFIRMED


@pytest.mark.parametrize("remark", [False, True])
def test_a_policy_named_above_its_dates_is_not_called_missing(remark: bool) -> None:
    umbrella = {40: "UMBRELLA LIABILITY"}, {40: "XS-1001", 340: "07/01/2026", 390: "07/01/2027"}
    if remark:
        page = PAGE | {552: {40: "Excess policy, $5,000,000, ends 07/01/2027"}}
        result = fields(page=page)
    else:
        result = fields(None, PAGE, {100: umbrella[0], 112: umbrella[1]})

    assert result[UMBRELLA_LIMIT].status is UNCLEAR
    assert result[FieldName.UMBRELLA_POLICY_NUMBER].status is UNCLEAR


def test_a_skipped_policy_is_noticed_without_the_headings_of_the_form() -> None:
    page = {top: texts for top, texts in PAGE.items() if top != 260}

    result = fields(boxes(GENERAL), page)

    assert result[AUTO_NUMBER].status is UNCLEAR
    assert result[WORKERS_NUMBER].status is MISSING


def test_a_policy_in_the_remarks_is_not_called_missing() -> None:
    result = fields(page=changed(540, {40: "Workers compensation ends 03/31/2027."}))

    assert result[WORKERS_NUMBER].status is UNCLEAR


def test_the_dates_of_another_policy_below_do_not_count() -> None:
    page = changed(490, {60: "Commercial Property", 340: "08/01/2026", 390: "07/31/2027"})

    assert fields(page=page)[WORKERS_NUMBER].status is MISSING


def test_nothing_is_called_missing_if_another_page_is_a_certificate_too() -> None:
    assert fields(None, PAGE, PAGE)[WORKERS_NUMBER].status is UNCLEAR


@pytest.mark.parametrize(
    ("row", "remark", "text", "expected"),
    [
        pytest.param("Y", None, "Work at the site.", (FOUND, True), id="both have the column"),
        pytest.param("N", None, "Work at the site.", (UNCONFIRMED, False), id="another letter"),
        pytest.param(
            "Y", None, "Holder is additional insured.", (UNCONFIRMED, True), id="ignored remark"
        ),
        pytest.param(
            "Y", "yes", "Holder is additional insured.", (FOUND, True), id="remark agrees"
        ),
        pytest.param("Y", "no", "Not an additional insured.", (UNCLEAR, None), id="contradiction"),
        pytest.param(None, None, "Work at the site.", (UNCLEAR, None), id="skipped"),
        # The model says "yes" too easily, and a person could tick it without looking.
        pytest.param(None, "yes", "Work at the site.", (UNCLEAR, None), id="invented remark"),
        pytest.param(
            None, "yes", "Holder is additional insured.", (UNCONFIRMED, True), id="only a remark"
        ),
    ],
)
def test_a_yes_or_no_needs_its_column(
    row: str | None, remark: str | None, text: str, expected: tuple[FieldStatus, bool | None]
) -> None:
    copied = boxes(
        GENERAL | {"addl_insd": row},
        AUTO,
        remarks={"additional_insured": remark, "waiver_of_subrogation": None},
    )

    field = fields(copied, changed(540, {40: text}))[ADDITIONAL]

    assert (field.status, field.value) == expected


def test_the_insured_is_found_beside_the_insurers_if_its_label_is_unreadable() -> None:
    page = {top: texts for top, texts in changed(222, {310: "INSURER F :"}).items() if top != 187}

    assert fields(page=page)[FieldName.INSURED_NAME].status is FOUND
    agency = fields(boxes(insured="Harbor Example Agency"), page)
    assert agency[FieldName.INSURED_NAME].status is UNCONFIRMED


HOLDER = FieldName.CERTIFICATE_HOLDER


@pytest.mark.parametrize(
    "below",
    [
        pytest.param({40: "and Example Property Partners"}, id="more companies"),
        pytest.param({44: "of Greater Testville"}, id="slightly indented"),
        pytest.param(
            {40: "DBA Sample Builders", 310: "THE EXPIRATION DATE"}, id="notice beside it"
        ),
    ],
)
@pytest.mark.parametrize("scale", [1, 1700 / 612])
def test_a_holder_whose_name_goes_on_below_is_for_a_person(
    below: dict[int, str], scale: float
) -> None:
    """The model can stop at the first line of a longer name."""
    field = fields(page=PAGE | {671: below}, scale=scale)[HOLDER]

    assert (field.status, field.value) == (UNCONFIRMED, "Sample General Contractors Inc.")
    assert field.evidence


@pytest.mark.parametrize(
    "below",
    [
        pytest.param({671: {40: "12 Example Street"}}, id="street"),
        pytest.param({671: {40: "P.O. Box A"}}, id="post box"),
        pytest.param({671: {40: "PO BOX l2"}}, id="post box on a scan"),
        pytest.param({671: {40: "Testville, NY"}}, id="city and state"),
        pytest.param({671: {40: "Attn: Example Office"}}, id="attention"),
        pytest.param({671: {40: "c/o Example Office"}}, id="care of"),
        pytest.param({671: {40: "~ .l"}}, id="noise of a scan"),
        pytest.param({671: {310: "SHOULD ANY OF THE ABOVE"}}, id="only the notice beside it"),
        pytest.param({710: {40: "Something else"}}, id="far below"),
    ],
)
def test_a_holder_with_an_address_or_nothing_below_is_found(below: Page) -> None:
    assert fields(page=PAGE | below)[HOLDER].status is FOUND


def test_without_a_name_the_field_is_for_a_person() -> None:
    result = fields(boxes(insured=None, certificate_holder=" "))

    assert result[FieldName.INSURED_NAME].status is UNCLEAR
    assert result[FieldName.CERTIFICATE_HOLDER].status is UNCLEAR


@pytest.mark.parametrize("name", ["x" * 201, "a\0b", "---"])
def test_a_value_that_nobody_could_confirm_is_left_out(name: str) -> None:
    assert fields(boxes(insured=name))[FieldName.INSURED_NAME].status is UNCLEAR


def test_a_page_without_any_label_confirms_nothing_but_names() -> None:
    page = {top: texts for top, texts in PAGE.items() if top in (192, 660)}

    result = fields(page=page)

    assert {name for name, field in result.items() if field.status is FOUND} <= {
        FieldName.INSURED_NAME,
        FieldName.CERTIFICATE_HOLDER,
    }


def test_a_page_without_text_is_no_problem() -> None:
    result = compare(boxes(), replace(document(PAGE), lines=()), 1).fields

    assert FOUND not in {field.status for field in result.values()}


def on_form(
    copied: Boxes | None = None, top: int = 590, texts: dict[int, str] | None = None
) -> dict[FieldName, ExtractedField]:
    """Compare with a page that has the labels at their usual places (ADR 29)."""
    return fields(copied, changed(top, texts or {}, FORM_PAGE))


# In the order of POLICIES.
ALL = (GENERAL, AUTO, WORKERS, UMBRELLA)
WORKERS_STARTS = FieldName.WORKERS_COMPENSATION_EFFECTIVE_DATE
WORKERS_ENDS = FieldName.WORKERS_COMPENSATION_EXPIRY_DATE


def test_everything_on_the_form_is_found() -> None:
    result = fields(boxes(*ALL), FORM_PAGE)

    assert {field.status for field in result.values()} == {FOUND}
    assert result[WORKERS_ENDS].value == date(2027, 7, 31)
    assert result[UMBRELLA_LIMIT].value == 5_000_000


@pytest.mark.parametrize(
    ("name", "top", "texts"),
    [
        pytest.param(GL_EACH, 312, {428: "EA~H 0C~URR#E"}, id="each occurrence"),
        pytest.param(GL_AGGREGATE, 360, {428: "G#N~RAL A6~R"}, id="aggregate"),
        pytest.param(AUTO_LIMIT, 394, {428: "fE~~#1NGLE LIMIT"}, id="auto limit"),
        pytest.param(UMBRELLA_LIMIT, 455, {428: "EA~H 0C~URR#E"}, id="umbrella limit"),
        pytest.param(GL_STARTS, 322, {214: "~~#1"}, id="effective date without a number"),
        pytest.param(GL_ENDS, 322, {214: "~~#1"}, id="expiry date without a number"),
        pytest.param(GL_INSURER, 322, {214: "~~#1"}, id="insurer without a number"),
        pytest.param(
            GL_INSURER,
            181,
            {309: "INSURER A", 347: ":Example Mutual Insurance Co.", 360: ""},
            id="colon",
        ),
        pytest.param(AUTO_INSURER, 193, {360: "Placeholder Casualty12345"}, id="company number"),
        pytest.param(WORKERS_STARTS, 505, {214: "~~#1"}, id="workers' effective date"),
        pytest.param(WORKERS_ENDS, 505, {214: "~~#1"}, id="workers' expiry date"),
        pytest.param(
            FieldName.WORKERS_COMPENSATION_INSURER, 505, {214: "~~#1"}, id="workers' insurer"
        ),
        pytest.param(FieldName.UMBRELLA_EXPIRY_DATE, 467, {214: "~~#1"}, id="umbrella expiry date"),
        pytest.param(FieldName.UMBRELLA_INSURER, 467, {214: "~~#1"}, id="umbrella insurer"),
        pytest.param(ADDITIONAL, 296, {177: "A~#", 197: "~~#"}, id="yes or no without a heading"),
        pytest.param(WAIVER, 296, {177: "A~#", 197: "~~#"}, id="waiver without a heading"),
    ],
)
@pytest.mark.parametrize("scale", [1, 1700 / 612])
def test_a_box_is_found_by_its_usual_place(
    name: FieldName, top: int, texts: dict[int, str], scale: float
) -> None:
    field = fields(boxes(*ALL), changed(top, texts, FORM_PAGE), scale=scale)[name]

    assert field.status is FOUND
    assert field.evidence


@pytest.mark.parametrize(
    ("name", "wrong", "top", "texts"),
    [
        pytest.param(GL_EACH, {"each_occurrence": "300000"}, 312, {428: "#"}, id="next limit"),
        pytest.param(GL_AGGREGATE, {"aggregate": "1000000"}, 360, {428: "#"}, id="limit above"),
        pytest.param(GL_ENDS, {"expiry": "07/01/2026"}, 322, {214: "#"}, id="other column"),
        pytest.param(GL_ENDS, {"expiry": "09/14/2027"}, 322, {214: "#"}, id="other policy"),
        pytest.param(GL_INSURER, {"letter": "B"}, 322, {214: "#"}, id="other letter"),
        pytest.param(ADDITIONAL, {"addl_insd": "N"}, 296, {177: "#", 197: "#"}, id="other answer"),
        # The label is on the same line, but the amount is below another one.
        pytest.param(GL_EACH, {}, 312, {530: "", 470: "1,000,000"}, id="outside the box"),
        pytest.param(GL_EACH, {}, 312, {530: "$", 470: "1,000,000"}, id="only a sign inside"),
    ],
)
def test_a_value_from_another_box_of_the_form_is_not_found(
    name: FieldName, wrong: dict[str, str], top: int, texts: dict[int, str]
) -> None:
    assert on_form(boxes(GENERAL | wrong, AUTO), top, texts)[name].status is UNCONFIRMED


@pytest.mark.parametrize(
    ("name", "top", "texts"),
    [
        pytest.param(GL_ENDS, 334, {384: "01/01/2026"}, id="dates"),
        pytest.param(GL_EACH, 312, {428: "#", 575: "500,000"}, id="limits"),
        pytest.param(GL_ENDS, 334, {384: "CONTINUOUS"}, id="a date without a number"),
        pytest.param(GL_INSURER, 334, {22: "B"}, id="letters"),
        pytest.param(GL_INSURER, 334, {22: "8"}, id="a damaged letter"),
        pytest.param(ADDITIONAL, 334, {182: "N"}, id="answers"),
    ],
)
def test_two_values_in_one_box_are_for_a_person(
    name: FieldName, top: int, texts: dict[int, str]
) -> None:
    without_labels = changed(296, {177: "#", 197: "#"}, changed(322, {214: "~~#1"}, FORM_PAGE))

    page = changed(top, texts, without_labels)
    assert fields(boxes(*ALL), page)[name].status is UNCONFIRMED


@pytest.mark.parametrize("name", ["PROFESSIONAL LIABILITY", "POLLUTION", "AUTOMOBILE LIABILITY"])
@pytest.mark.parametrize("heading", ["ADDL", "#"])
def test_the_row_of_another_policy_is_not_ours_at_its_usual_place(name: str, heading: str) -> None:
    # A number such as GL-1001 would name our policy.
    page = changed(322, {53: name, 214: "SYN-1001"}, changed(296, {177: heading}, FORM_PAGE))

    result = fields(boxes(GENERAL | {"policy_number": "SYN-1001"}, *ALL[1:]), page)

    for field in (GL_NUMBER, GL_INSURER, GL_STARTS, GL_ENDS):
        assert result[field].status is UNCONFIRMED
    if name != "AUTOMOBILE LIABILITY":
        assert result[ADDITIONAL].status is UNCONFIRMED


@pytest.mark.parametrize(
    ("name", "damaged", "wrong"),
    [
        pytest.param(GL_ENDS, {384: "~~/~~/~~"}, {"expiry": "06/30/2026"}, id="date"),
        pytest.param(GL_ENDS, {384: ""}, {"expiry": "06/30/2026"}, id="no trace of the date"),
        pytest.param(GL_INSURER, {22: ""}, {"letter": "B"}, id="letter"),
    ],
)
def test_a_second_policy_does_not_fill_the_gaps_of_the_first(
    name: FieldName, damaged: dict[int, str], wrong: dict[str, str]
) -> None:
    second = {22: "B", 214: "GL-SYN-0999", 337: "07/01/2025", 384: "06/30/2026"}
    page = changed(348, second, changed(322, damaged, FORM_PAGE))

    assert fields(boxes(GENERAL | wrong, AUTO), page)[name].status is UNCONFIRMED


def test_a_skipped_row_is_noticed_beside_a_refused_date() -> None:
    page = changed(336, {337: "01/02/2025"}, changed(322, {424: "1"}, FORM_PAGE))

    result = fields(page=page)

    for name in (GL_NUMBER, GL_INSURER, GL_STARTS, GL_ENDS):
        assert result[name].status is UNCONFIRMED


@pytest.mark.parametrize("amount", ["$25,000 000", "$25,000 OOO"])
@pytest.mark.parametrize("label", ["EACH OCCURRENCE", "#"])
def test_a_part_of_an_amount_is_not_the_amount(amount: str, label: str) -> None:
    page = changed(312, {428: label, 530: amount}, FORM_PAGE)

    whole = fields(boxes(GENERAL | {"each_occurrence": "25,000,000"}, AUTO), page)
    part = fields(boxes(GENERAL | {"each_occurrence": "25,000"}, AUTO), page)

    assert whole[GL_EACH].status is FOUND
    assert part[GL_EACH].status is UNCONFIRMED


def test_an_answer_that_the_model_skipped_for_one_policy_is_for_a_person() -> None:
    page = changed(406, {182: "Y"}, changed(296, {177: "#", 197: "#"}, FORM_PAGE))

    assert fields(boxes(*ALL), page)[ADDITIONAL].status is UNCONFIRMED


def test_a_contradiction_in_the_remarks_counts_for_usual_places_too() -> None:
    page = changed(590, {21: "Coverage ends 03/31/2027."}, changed(322, {214: "#"}, FORM_PAGE))

    assert fields(page=page)[GL_ENDS].status is UNCONFIRMED


def test_no_other_date_or_amount_of_the_form_is_ever_found() -> None:
    """The model could copy any of them into any box."""
    shown = [text for texts in FORM_PAGE.values() for text in texts.values()]
    days = {text for text in shown if text.count("/") == 2 and text[0].isdigit()}
    amounts = {text for text in shown if text.endswith(",000")}
    rows = dict(zip(POLICIES, ALL, strict=True))
    tried = 0
    for unreadable in ({}, {214: "~~#1"}):
        page = FORM_PAGE
        for top in (322, 406, 467, 505):
            page = changed(top, unreadable, page)
        for start, row in rows.items():
            for part, end, values in (
                ("effective", "effective_date", days),
                ("expiry", "expiry_date", days),
                ("each_occurrence", "limit", amounts),
            ):
                if end == "limit" and row is WORKERS:
                    continue
                name = GL_EACH if (row, end) == (GENERAL, "limit") else FieldName(start + end)
                others = [each for each in rows.values() if each is not row]
                usual = fields(boxes(row, *others), FORM_PAGE)[name]
                for value in values:
                    field = fields(boxes(row | {part: value}, *others), page)[name]
                    assert field.status is not FOUND or field.value == usual.value
                    tried += 1
    assert tried > 150


@pytest.mark.parametrize(
    ("remark", "text", "expected"),
    [
        pytest.param("no", "Work at the site.", (UNCONFIRMED, False), id="not stated"),
        pytest.param("no", "Subrogation is not waived.", (UNCONFIRMED, False), id="denied"),
        pytest.param("yes", "Work at the site.", (UNCLEAR, None), id="invented"),
        pytest.param("yes", "Waiver of subrogation applies.", (UNCONFIRMED, True), id="stated"),
    ],
)
def test_a_yes_from_the_remarks_needs_a_remark_about_it(
    remark: str, text: str, expected: tuple[FieldStatus, bool | None]
) -> None:
    copied = boxes(remarks={"additional_insured": None, "waiver_of_subrogation": remark})

    field = fields(copied, changed(540, {40: text}))[WAIVER]

    assert (field.status, field.value) == expected


@pytest.mark.parametrize("text", ["L GL-SYN-1001", "GL-SYN-1001 02"])
def test_a_part_of_a_policy_number_is_for_a_person(text: str) -> None:
    result = fields(page=changed(304, {250: text}))

    assert result[GL_NUMBER].status is UNCONFIRMED
    assert result[GL_STARTS].status is FOUND


def test_a_remark_on_two_lines_supports_a_yes() -> None:
    copied = boxes(
        GENERAL | {"subr_wvd": None},
        AUTO,
        remarks={"additional_insured": None, "waiver_of_subrogation": "yes"},
    )
    page = changed(304, {226: ""}) | {540: {40: "There is a waiver of"}, 550: {40: "subrogation."}}

    field = fields(copied, page)[WAIVER]

    assert (field.status, field.value) == (UNCONFIRMED, True)


def test_a_remark_can_end_like_the_label_below_it() -> None:
    """The real label is unreadable on this page."""
    page = PAGE | {
        540: {40: "There is a waiver of subrogation for the certificate holder."},
        640: {40: "C~RT#", 310: "CANCELLATION"},
    }
    copied = boxes(
        GENERAL | {"subr_wvd": None},
        AUTO,
        remarks={"additional_insured": None, "waiver_of_subrogation": "yes"},
    )

    field = fields(copied, changed(304, {226: ""}, page))[WAIVER]

    assert (field.status, field.value) == (UNCONFIRMED, True)


def test_remarks_are_read_from_the_table_on_if_their_label_is_unreadable() -> None:
    """A page can be longer than usual, so they start higher than expected."""
    upper = {top: texts for top, texts in FORM_PAGE.items() if top < 574}
    lower = {top + 216: texts for top, texts in FORM_PAGE.items() if top > 600}
    page = upper | lower | {590: {21: "The holder is an additional insured."}}
    remarks = {"additional_insured": "yes", "waiver_of_subrogation": None}
    copied = boxes(GENERAL | {"addl_insd": None}, AUTO, WORKERS, UMBRELLA, remarks=remarks)

    field = fields(copied, changed(322, {182: ""}, page))[ADDITIONAL]

    assert (field.status, field.value) == (UNCONFIRMED, True)


@pytest.mark.parametrize(
    ("letter", "expected"),
    [pytest.param("Y", UNCONFIRMED, id="a letter"), pytest.param(None, UNCLEAR, id="no letter")],
)
def test_a_remark_on_two_lines_can_contradict_the_column(
    letter: str | None, expected: FieldStatus
) -> None:
    """The model did not copy the remark."""
    remarks = {
        540: {40: "The holder is not an additional"},
        550: {40: "insured under the policy."},
    }
    page = changed(304, {205: letter or ""}) | remarks

    result = fields(boxes(GENERAL | {"addl_insd": letter}, AUTO), page)

    assert result[ADDITIONAL].status is expected


@pytest.mark.parametrize(
    "printed",
    [
        "If the certificate holder is an ADDITIONAL INSURED, the policies must be endorsed.",
        "Holder is additional insured.",
    ],
)
def test_words_on_another_page_do_not_support_an_answer_about_this_one(printed: str) -> None:
    """The model sees only one page, and the form prints a notice about it."""
    copied = boxes(
        GENERAL | {"addl_insd": None},
        AUTO,
        remarks={"additional_insured": "yes", "waiver_of_subrogation": None},
    )

    field = fields(copied, PAGE, {100: {28: printed}})[ADDITIONAL]

    assert (field.status, field.value) == (UNCLEAR, None)


@pytest.mark.parametrize(
    ("top", "texts"),
    [
        pytest.param(334, {214: "-02"}, id="next line"),
        pytest.param(348, {214: "GL-SYN-5005"}, id="a second number"),
        pytest.param(322, {214: "L", 240: "GL-SYN-1001"}, id="far away on the same line"),
    ],
)
def test_a_policy_number_fills_its_box(top: int, texts: dict[int, str]) -> None:
    assert fields(boxes(*ALL), FORM_PAGE)[GL_NUMBER].status is FOUND

    result = fields(boxes(*ALL), changed(top, texts, FORM_PAGE))

    assert result[GL_NUMBER].status is UNCONFIRMED


@pytest.mark.parametrize("name", ["Northwind Example Vehicles LLC", "Example Locations Inc."])
def test_a_company_can_have_the_words_of_the_label_of_the_remarks(name: str) -> None:
    """Otherwise the remarks start above the table, whose heading has "SUBR"."""
    copied = boxes(
        *(row | {"subr_wvd": None} for row in ALL),
        insured=name,
        remarks={"additional_insured": None, "waiver_of_subrogation": "yes"},
    )
    page = changed(197, {60: name}, changed(505, {201: ""}, FORM_PAGE))

    no_label = {top: texts for top, texts in page.items() if top not in (575, 659)}
    no_heading = page | {301: {75: "#", 247: "#", 499: "LIMITS"}}
    for text in (page, no_label, no_heading):
        field = fields(copied, text)[WAIVER]

        assert (field.status, field.value) == (UNCLEAR, None)


@pytest.mark.parametrize(
    ("page", "quote"),
    [
        pytest.param(changed(304, {250: "L GL-SYN-1001"}), "L GL-SYN-1001", id="no layout"),
        pytest.param(
            changed(304, {250: "GL-SYN-1001 02 03"}), "GL-SYN-1001 02 03", id="two more words"
        ),
        pytest.param(
            changed(304, {250: "12 L GL-SYN-1001"}), "12 L GL-SYN-1001", id="two words before"
        ),
        pytest.param(
            changed(322, {214: "L", 240: "GL-SYN-1001"}, FORM_PAGE), "L GL-SYN-1001", id="beside it"
        ),
        pytest.param(
            changed(348, {214: "GL-SYN-5005"}, FORM_PAGE), "GL-SYN-1001 GL-SYN-5005", id="below it"
        ),
    ],
)
def test_a_person_sees_what_else_is_in_the_box_of_a_policy_number(page: Page, quote: str) -> None:
    """The number alone would look like a match."""
    field = fields(boxes(*ALL) if 575 in page else None, page)[GL_NUMBER]

    assert (field.status, field.value) == (UNCONFIRMED, "GL-SYN-1001")
    assert field.evidence
    assert field.evidence.quote == quote


def test_a_number_like_a_date_is_no_other_date_if_there_is_dirt_beside_it() -> None:
    number = "12-34-5678"
    page = changed(505, {214: number, 258: "L"}, FORM_PAGE)

    result = fields(boxes(GENERAL, AUTO, UMBRELLA, WORKERS | {"policy_number": number}), page)

    assert result[FieldName.WORKERS_COMPENSATION_POLICY_NUMBER].status is UNCONFIRMED
    assert result[WORKERS_STARTS].status is FOUND
    assert result[WORKERS_ENDS].status is FOUND
    assert result[FieldName.WORKERS_COMPENSATION_INSURER].status is FOUND


def test_a_company_can_have_the_words_of_that_label_without_a_layout_too() -> None:
    name = "Northwind Example Vehicles LLC"
    top = next(
        top for top, texts in PAGE.items() if "Northwind Example Roofing LLC" in texts.values()
    )
    left = next(left for left, text in PAGE[top].items() if text.startswith("Northwind"))
    copied = boxes(
        GENERAL | {"subr_wvd": None},
        AUTO,
        insured=name,
        remarks={"additional_insured": None, "waiver_of_subrogation": "yes"},
    )
    page = changed(top, {left: name}, changed(304, {226: ""}))

    field = fields(copied, page)[WAIVER]

    assert (field.status, field.value) == (UNCLEAR, None)


def test_a_label_right_before_a_policy_number_is_not_a_part_of_it() -> None:
    result = fields(page=changed(304, {250: "No: GL-SYN-1001"}))

    assert result[GL_NUMBER].status is FOUND


EVENT = "Event on 10/03/2026 through 10/11/2026."
DATES = {GL_STARTS, GL_ENDS, FieldName.AUTO_LIABILITY_EFFECTIVE_DATE, AUTO_ENDS}
# The certificate has none of these policies.
NOT_STATED = {name for name in FieldName if name.startswith(("workers_compensation_", "umbrella_"))}


def with_remarks(*remarks: str, page: Page = PAGE) -> Page:
    return page | {540 + 10 * index: {40: remark} for index, remark in enumerate(remarks)}


def test_an_unexplained_remark_is_shown_with_what_waits_only_for_it() -> None:
    result = reading(page=with_remarks(EVENT))

    assert result.remarks
    [place] = result.remarks.places
    assert (place.page, place.quote, place.box) == (1, EVENT, Box(40, 540, 192, 548))
    assert result.remarks.fields == DATES | NOT_STATED
    # Until a person says so, nothing changes.
    assert {result.fields[name].status for name in DATES} == {UNCONFIRMED}
    assert {result.fields[name].status for name in NOT_STATED} == {UNCLEAR}


@pytest.mark.parametrize(
    "remark",
    [
        EVENT,
        "General liability ends 03/31/2027.",
        "Leased equipment: $400,000",
        "Excess policy, $5,000,000, ends 07/01/2027",
        "Workers compensation: $500,000",
    ],
)
def test_without_the_remark_its_fields_would_have_been_read(remark: str) -> None:
    result, plain = reading(page=with_remarks(remark)), fields()

    assert result.remarks
    settled = {UNCONFIRMED: FOUND, UNCLEAR: MISSING}
    assert {
        name: settled[field.status] if name in result.remarks.fields else field.status
        for name, field in result.fields.items()
    } == {name: field.status for name, field in plain.items()}
    assert {name: field.value for name, field in result.fields.items()} == {
        name: field.value for name, field in plain.items()
    }


def test_a_remark_on_another_page_is_shown_there() -> None:
    result = reading(None, PAGE, {100: {40: EVENT}})

    assert result.remarks
    assert [place.page for place in result.remarks.places] == [2]


@pytest.mark.parametrize(
    ("name", "top", "texts"),
    [
        pytest.param(GL_EACH, 280, {540: "$ 9,000,000"}, id="another amount"),
        pytest.param(GL_ENDS, 304, {390: "06/30/2028"}, id="another date"),
        pytest.param(GL_ENDS, 292, {390: "05/05/2025"}, id="a second row"),
        pytest.param(WORKERS_NUMBER, 452, {340: "08/01/2026"}, id="a policy that was skipped"),
    ],
)
def test_a_field_with_another_doubt_does_not_wait_only_for_the_remark(
    name: FieldName, top: int, texts: dict[int, str]
) -> None:
    remark = "Event on 10/03/2026, $400,000"
    result = reading(page=changed(top, texts, with_remarks(remark)))

    assert fields(page=changed(top, texts))[name].status in (UNCONFIRMED, UNCLEAR)
    assert result.remarks
    assert result.remarks.fields
    assert name not in result.remarks.fields


def test_a_limit_that_can_be_cut_off_does_not_wait_only_for_the_remark() -> None:
    copied = boxes(GENERAL | {"each_occurrence": "$ 1,000,"}, AUTO)
    page = changed(280, {540: "$ 1,000,"}, with_remarks("Event on 10/03/2026, $400,000"))

    result = reading(copied, page)

    assert result.fields[GL_EACH].value == 1_000
    assert result.remarks
    assert result.remarks.fields & {GL_EACH, GL_AGGREGATE} == {GL_AGGREGATE}


@pytest.mark.parametrize(
    "page",
    [
        # The layout of the form still says where the table ends.
        pytest.param(changed(575, {21: "#"}, FORM_PAGE), id="no label"),
        pytest.param(changed(197, {60: "Example Vehicles LLC"}, FORM_PAGE), id="a name like it"),
    ],
)
def test_a_row_of_the_table_is_never_a_remark(page: Page) -> None:
    # The model skipped a policy, so the dates and amounts of its row are unexplained.
    copied = boxes(GENERAL, AUTO, UMBRELLA)

    alone = reading(copied, page)
    both = reading(copied, changed(590, {21: "Event on 10/03/2026"}, page))

    assert alone.fields[WORKERS_NUMBER].status is UNCLEAR
    assert alone.remarks is None
    assert both.remarks
    assert [place.quote for place in both.remarks.places] == ["Event on 10/03/2026"]
    assert GL_ENDS in both.remarks.fields
    assert not any(name.startswith("workers_compensation_") for name in both.remarks.fields)


@pytest.mark.parametrize("row", ["OWNED VEHICLES", "HIRED / VEHICLES", "ALL LOCATIONS"])
def test_a_row_with_a_word_of_the_label_does_not_end_the_table(row: str) -> None:
    # The model skipped the policy below that row.
    workers = {250: "WC-SYN-3003", 340: "08/01/2026", 390: "07/31/2027"}

    result = reading(page=PAGE | {380: {60: row}, 452: workers})

    assert result.fields[WORKERS_NUMBER].status is UNCLEAR
    assert result.remarks is None


@pytest.mark.parametrize(
    "page",
    [
        pytest.param({520: {40: "#"}}, id="no label"),
        pytest.param(
            {260: {40: "#"}, 192: {40: "Example Vehicles LLC"}}, id="a name and no headings"
        ),
        pytest.param({192: {40: "Example Vehicles LLC"}}, id="a name like the label"),
        pytest.param(
            {150: {40: "DESCRIPTION OF OPERATIONS / LOCATIONS"}}, id="the label above the table"
        ),
    ],
)
def test_nothing_is_asked_if_a_row_of_the_table_could_be_meant(page: Page) -> None:
    result = reading(page=with_remarks("Event on 10/03/2026", page=PAGE | page))

    assert result.fields[GL_ENDS].status is UNCONFIRMED
    assert result.remarks is None


def test_the_label_is_enough_if_the_headings_of_the_table_are_unreadable() -> None:
    result = reading(page=with_remarks("Event on 10/03/2026", page=PAGE | {260: {40: "#"}}))

    assert result.remarks
    assert [place.quote for place in result.remarks.places] == ["Event on 10/03/2026"]


def test_the_limits_of_only_one_of_two_policies_do_not_wait_only_for_the_remark() -> None:
    second = GENERAL | {"policy_number": "GL-SYN-9009", "aggregate": None}

    result = reading(boxes(GENERAL, second, AUTO), with_remarks("Leased equipment: $400,000"))

    assert result.remarks
    assert result.remarks.fields & {GL_AGGREGATE, AUTO_LIMIT} == {AUTO_LIMIT}


@pytest.mark.parametrize(
    ("top", "texts", "remark"),
    [
        pytest.param(366, {340: "~~", 390: "~~"}, "Auto liability ends 03/31/2027.", id="dates"),
        pytest.param(352, {540: "~~"}, "Auto liability: $400,000", id="a limit"),
    ],
)
def test_only_remarks_that_something_waits_for_are_shown(
    top: int, texts: dict[int, str], remark: str
) -> None:
    unread = changed(top, texts)

    alone = reading(page=with_remarks(remark, page=unread))
    both = reading(page=with_remarks(remark, EVENT, "Work at the site.", page=unread))

    assert alone.remarks is None
    assert both.remarks
    assert [place.quote for place in both.remarks.places] == [EVENT]


def test_nothing_is_asked_without_such_a_remark() -> None:
    assert reading().remarks is None


@pytest.mark.parametrize(("count", "is_asked"), [(5, True), (6, False)])
def test_a_long_list_of_remarks_is_not_asked_about(count: int, is_asked: bool) -> None:
    result = reading(page=with_remarks(*[EVENT] * count))

    assert (result.remarks is not None) == is_asked
    assert result.fields[GL_ENDS].status is UNCONFIRMED
