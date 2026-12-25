"""A value from the picture counts as read only if the text behind it fits, in the right place."""

from dataclasses import replace
from datetime import date

import pytest

from coverlane.application.boxes import Boxes
from coverlane.application.policies import POLICIES
from coverlane.application.witness import compare
from coverlane.domain.certificate import ExtractedField, FieldName, FieldStatus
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
    result = compare(boxes(), replace(document(PAGE), lines=()), 1)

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


@pytest.mark.parametrize("amount", ["$1,000 000", "$1,000 OOO"])
@pytest.mark.parametrize("label", ["EACH OCCURRENCE", "#"])
def test_a_part_of_an_amount_is_not_the_amount(amount: str, label: str) -> None:
    page = changed(312, {428: label, 530: amount}, FORM_PAGE)

    assert fields(page=page)[GL_EACH].status is FOUND
    part = fields(boxes(GENERAL | {"each_occurrence": "1,000"}, AUTO), page)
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


# The lines of the form cut off the tails of letters: "p" becomes "o" or "n", and "y" becomes "v".
@pytest.mark.parametrize(
    ("name", "copied", "top", "texts"),
    [
        pytest.param(GL_INSURER, {}, 181, {360: "Examole Mutual lnsurance Co."}, id="insurer"),
        pytest.param(
            GL_INSURER, {}, 181, {360: "Examnle Mutual 1nsurance Co. 12345"}, id="with its number"
        ),
        pytest.param(AUTO_INSURER, {"B": "Any Casualty"}, 193, {360: "Anv Casualtv"}, id="y"),
        pytest.param(
            FieldName.INSURED_NAME, {}, 197, {60: "Northwind Examole Roofina LLC"}, id="insured"
        ),
        pytest.param(
            FieldName.INSURED_NAME,
            {},
            197,
            {21: "INSURED", 60: "Northwind Examole Roofing LLC"},
            id="insured beside its label",
        ),
        pytest.param(
            FieldName.CERTIFICATE_HOLDER,
            {},
            690,
            {21: "Samole General Contractors lnc."},
            id="holder",
        ),
    ],
)
def test_a_name_in_its_own_box_may_have_letters_without_tails(
    name: FieldName, copied: dict[str, str], top: int, texts: dict[int, str]
) -> None:
    insurers = {"A": "Example Mutual Insurance Co.", "B": "Placeholder Casualty"} | copied

    result = fields(boxes(*ALL, insurers=insurers), changed(top, texts, FORM_PAGE))

    assert result[name].status is FOUND


@pytest.mark.parametrize(
    "company",
    [
        pytest.param("Example Mutual Assurance Co.", id="another company"),
        pytest.param("Exomple Mutual Insurance Co.", id="another letter"),
        pytest.param("Example Mutual Insurance Co. of Ohio", id="a longer name"),
        pytest.param("Example Mutual Insurance", id="a shorter name"),
        pytest.param("Exam Mutual Insurance Co.", id="fewer letters"),
    ],
)
def test_another_name_in_the_box_is_not_the_copied_one(company: str) -> None:
    page = changed(181, {360: company}, FORM_PAGE)

    assert fields(boxes(*ALL), page)[GL_INSURER].status is UNCONFIRMED


def test_the_text_may_lose_a_tail_but_the_copy_may_not() -> None:
    insurers = {"A": "Examole Mutual Insurance Co.", "B": "Placeholder Casualty"}

    assert fields(boxes(*ALL, insurers=insurers), FORM_PAGE)[GL_INSURER].status is UNCONFIRMED


def test_letters_without_tails_do_not_count_outside_the_box_or_in_a_policy_number() -> None:
    number = GENERAL | {"policy_number": "GLY-1001"}
    page = changed(322, {214: "GLV-1001"}, changed(197, {60: "~~#", 100: ""}, FORM_PAGE))
    page = changed(590, {21: "Northwind Examole Roofing LLC"}, page)

    result = fields(boxes(number, *ALL[1:]), page)

    assert result[GL_NUMBER].status is UNCONFIRMED
    assert result[FieldName.INSURED_NAME].status is UNCONFIRMED


def test_the_insured_is_found_by_its_usual_place_if_no_label_near_it_is_readable() -> None:
    page = changed(
        191, {21: "1~#URED"}, changed(181, {309: "#"}, changed(193, {309: "#"}, FORM_PAGE))
    )
    for top in (205, 217, 230, 242):
        page = changed(top, {309: "#"}, page)

    assert fields(page=page)[FieldName.INSURED_NAME].status is FOUND
    agency = fields(boxes(insured="Harbor Example Agency"), page)
    assert agency[FieldName.INSURED_NAME].status is UNCONFIRMED


@pytest.mark.parametrize(
    ("additional", "waiver", "expected"),
    [
        pytest.param("Y", "N/A", True, id="swapped"),
        pytest.param("Y", "n / a", True, id="swapped, with spaces"),
        pytest.param("N/A", "Y", True, id="as printed"),
        pytest.param("Y", "Y", True, id="one letter too many"),
        pytest.param("Y", None, None, id="only in the wrong column"),
    ],
)
def test_the_form_has_no_additional_insured_for_workers_compensation(
    additional: str, waiver: str | None, expected: bool | None
) -> None:
    """It prints N/A there, so a letter that the model copied from it belongs to the next column."""
    workers = WORKERS | {"addl_insd": additional, "subr_wvd": waiver}
    page = changed(505, {182: "N/A"}, FORM_PAGE)

    result = fields(boxes(GENERAL, AUTO, workers, UMBRELLA), page)

    assert (result[ADDITIONAL].status, result[ADDITIONAL].value) == (FOUND, True)
    status = FOUND if expected else UNCLEAR
    assert (result[WAIVER].status, result[WAIVER].value) == (status, expected)


@pytest.mark.parametrize("remark", [None, "no"])
def test_a_letter_that_belongs_to_no_box_leaves_both_answers_to_a_person(
    remark: str | None,
) -> None:
    """It can be the waiver's letter, which the text lost."""
    rows = (GENERAL | {"addl_insd": None}, AUTO, WORKERS | {"addl_insd": "Y", "subr_wvd": None})
    remarks = {"additional_insured": remark, "waiver_of_subrogation": remark}
    page = changed(505, {201: ""}, changed(322, {182: ""}, FORM_PAGE))

    result = fields(boxes(*rows, UMBRELLA, remarks=remarks), page)

    assert (result[ADDITIONAL].status, result[WAIVER].status) == (UNCLEAR, UNCLEAR)


@pytest.mark.parametrize(
    ("remark", "text", "expected"),
    [
        pytest.param("no", "Work at the site.", (MISSING, None), id="not stated"),
        pytest.param("no", "Subrogation is not waived.", (UNCONFIRMED, False), id="denied"),
        pytest.param("yes", "Work at the site.", (UNCLEAR, None), id="invented"),
        pytest.param("yes", "Waiver of subrogation applies.", (UNCONFIRMED, True), id="stated"),
    ],
)
def test_an_answer_from_the_remarks_needs_a_remark_about_it(
    remark: str, text: str, expected: tuple[FieldStatus, bool | None]
) -> None:
    copied = boxes(remarks={"additional_insured": None, "waiver_of_subrogation": remark})

    field = fields(copied, changed(540, {40: text}))[WAIVER]

    assert (field.status, field.value) == expected


def test_a_letter_in_the_column_is_not_called_missing_because_of_a_no_in_the_remarks() -> None:
    copied = boxes(
        GENERAL | {"addl_insd": None},
        AUTO,
        remarks={"additional_insured": "no", "waiver_of_subrogation": None},
    )

    assert fields(copied)[ADDITIONAL].status is UNCLEAR


@pytest.mark.parametrize("text", ["L GL-SYN-1001", "GL-SYN-1001 02"])
def test_a_part_of_a_policy_number_is_for_a_person(text: str) -> None:
    result = fields(page=changed(304, {250: text}))

    assert result[GL_NUMBER].status is UNCONFIRMED
    assert result[GL_STARTS].status is FOUND


@pytest.mark.parametrize(
    ("name", "copied", "top", "texts"),
    [
        pytest.param(
            FieldName.INSURED_NAME,
            {"insured": "PAT EXAMPLE LLC"},
            197,
            {60: "NAT EXAMPLE LLC"},
            id="P and N",
        ),
        pytest.param(
            GL_INSURER,
            {"insurers": {"A": "GLC Example Insurance"}},
            181,
            {360: "AIC Example Insurance"},
            id="G and A, L and I",
        ),
        pytest.param(
            GL_INSURER, {"insurers": {"A": "Yale Example"}}, 181, {360: "Vale Example"}, id="Y"
        ),
    ],
)
def test_capital_letters_have_no_tail_to_lose(
    name: FieldName, copied: dict[str, str], top: int, texts: dict[int, str]
) -> None:
    result = fields(boxes(*ALL, **copied), changed(top, texts, FORM_PAGE))

    assert result[name].status is UNCONFIRMED


def test_a_name_in_the_remarks_is_not_the_holder_if_the_lower_part_is_elsewhere() -> None:
    """The table fits, but the remarks are longer than on the usual form."""
    page = {top: texts for top, texts in FORM_PAGE.items() if top < 650}
    page |= {
        700: {21: "Riverside Example District"},
        740: {21: "CERTIFICATE HOLDER", 309: "CANCELLATION"},
        752: {316: "SHOULD ANY OF THE ABOVE"},
        760: {21: "Sample General Contractors Inc."},
    }

    result = fields(boxes(certificate_holder="Riverside Example District"), page)

    assert result[FieldName.CERTIFICATE_HOLDER].status is UNCONFIRMED


@pytest.mark.parametrize(
    ("first", "second", "answer", "expected"),
    [
        pytest.param(
            "The holder is not an additional",
            "insured under the policy.",
            "no",
            (UNCONFIRMED, False),
            id="denied on two lines",
        ),
        pytest.param(
            "The holder is an additional",
            "insured under the policy.",
            "yes",
            (UNCONFIRMED, True),
            id="stated on two lines",
        ),
        pytest.param(
            "The holder is not an",
            "additiona1 lnsured.",
            "no",
            (UNCLEAR, None),
            id="denied, but damaged",
        ),
        pytest.param(
            "The holder is not an", "addt'l insured.", "no", (UNCLEAR, None), id="another word"
        ),
    ],
)
def test_a_remark_is_noticed_if_it_is_hard_to_read(
    first: str, second: str, answer: str, expected: tuple[FieldStatus, bool | None]
) -> None:
    copied = boxes(
        GENERAL | {"addl_insd": None},
        AUTO,
        remarks={"additional_insured": answer, "waiver_of_subrogation": None},
    )
    page = changed(550, {40: second}, changed(540, {40: first}, changed(304, {205: ""})))

    field = fields(copied, page)[ADDITIONAL]

    assert (field.status, field.value) == expected


def test_strokes_are_easily_mixed_up_in_remarks() -> None:
    copied = boxes(
        GENERAL | {"addl_insd": None, "subr_wvd": None},
        AUTO,
        remarks={"additional_insured": "no", "waiver_of_subrogation": "no"},
    )
    remarks = {540: {40: "The holder is not an add1tional lnsured."}, 550: {40: "Not wa1ved."}}

    result = fields(copied, changed(304, {205: "", 226: ""}) | remarks)

    assert (result[ADDITIONAL].status, result[WAIVER].status) == (UNCLEAR, UNCLEAR)


def test_a_remark_can_end_like_the_label_below_it() -> None:
    """The real label is unreadable on this page."""
    page = PAGE | {
        540: {40: "There is no waiver of subrogation for the certificate holder."},
        640: {40: "C~RT#", 310: "CANCELLATION"},
    }
    copied = boxes(
        GENERAL | {"subr_wvd": None},
        AUTO,
        remarks={"additional_insured": None, "waiver_of_subrogation": "no"},
    )

    field = fields(copied, changed(304, {226: ""}, page))[WAIVER]

    assert (field.status, field.value) == (UNCONFIRMED, False)


def test_remarks_are_read_from_the_table_on_if_their_label_is_unreadable() -> None:
    """A page can be longer than usual, so they start higher than expected."""
    upper = {top: texts for top, texts in FORM_PAGE.items() if top < 574}
    lower = {top + 216: texts for top, texts in FORM_PAGE.items() if top > 600}
    page = upper | lower | {590: {21: "The holder is not an additional insured."}}
    remarks = {"additional_insured": "no", "waiver_of_subrogation": None}
    copied = boxes(GENERAL | {"addl_insd": None}, AUTO, WORKERS, UMBRELLA, remarks=remarks)

    field = fields(copied, changed(322, {182: ""}, page))[ADDITIONAL]

    assert (field.status, field.value) == (UNCONFIRMED, False)


def test_a_no_is_not_called_missing_if_nobody_knows_where_the_remarks_start() -> None:
    page = {top: texts for top, texts in changed(304, {205: ""}).items() if top != 520}
    page |= {380: {40: "The holder is not an additional insured."}, 900: {40: "Page 1"}}
    remarks = {"additional_insured": "no", "waiver_of_subrogation": None}

    result = fields(boxes(GENERAL | {"addl_insd": None}, AUTO, remarks=remarks), page)

    assert result[ADDITIONAL].status is UNCLEAR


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


def test_a_damaged_name_in_the_remarks_is_not_the_holder() -> None:
    """No label below the remarks can be read, so nobody knows where they end."""
    page = {top: texts for top, texts in FORM_PAGE.items() if top < 650}
    page |= {700: {21: "Riverside Examole District"}}

    result = fields(boxes(certificate_holder="Riverside Example District"), page)

    assert result[FieldName.CERTIFICATE_HOLDER].status is UNCONFIRMED


def test_a_no_is_not_called_missing_if_the_column_cannot_be_found() -> None:
    copied = boxes(
        GENERAL | {"addl_insd": None},
        AUTO,
        remarks={"additional_insured": "no", "waiver_of_subrogation": None},
    )

    field = fields(copied, changed(260, {200: "#", 222: "#"}))[ADDITIONAL]

    assert field.status is UNCLEAR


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
