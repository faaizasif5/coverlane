"""A value from the picture counts as read only if the text behind it fits, in the right place.

The page here only has the labels that the code looks for. It is not a copy of the form.
"""

from dataclasses import replace
from datetime import date
from typing import Any

import pytest

from coverlane.application.boxes import Boxes
from coverlane.application.witness import compare
from coverlane.domain.certificate import ExtractedField, FieldName, FieldStatus
from coverlane.domain.document import Box, Document, Line, Word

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

# Each line has its place from the top, and each text its place from the left.
type Page = dict[int, dict[int, str]]
PAGE: Page = {
    170: {310: "INSURER(S) AFFORDING COVERAGE"},
    182: {310: "INSURER A :", 370: "Example Mutual Insurance Co."},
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


def document(page: Page, *others: Page) -> Document:
    lines: list[Line] = []
    for number, each in enumerate((page, *others), start=1):
        for top, texts in sorted(each.items()):
            words: list[Word] = []
            for start, text in sorted(texts.items()):
                left = float(start)
                for word in text.split():
                    words.append(Word(word, Box(left, top, left + 4 * len(word), top + 8)))
                    left += 4 * len(word) + 3
            lines.append(Line(len(lines) + 1, number, tuple(words)))
    return Document(tuple(lines), scanned=True)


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


def fields(
    copied: Boxes | None = None, page: Page = PAGE, *others: Page
) -> dict[FieldName, ExtractedField]:
    return compare(copied or boxes(), document(page, *others), 1)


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


def test_a_misread_number_shows_what_the_text_has() -> None:
    evidence = fields(page=changed(304, {250: "GL-SYN-1O01"}))[GL_NUMBER].evidence

    assert evidence
    assert evidence.quote == "GL-SYN-1O01"


def test_a_value_from_another_policy_is_not_found() -> None:
    mixed = GENERAL | {"expiry": "09/14/2027", "aggregate": "3000000"}

    result = fields(boxes(mixed, AUTO))

    assert result[GL_ENDS].status is UNCONFIRMED
    assert result[GL_AGGREGATE].status is UNCONFIRMED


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


def test_without_a_name_the_field_is_for_a_person() -> None:
    result = fields(boxes(insured=None, certificate_holder=" "))

    assert result[FieldName.INSURED_NAME].status is UNCLEAR
    assert result[FieldName.CERTIFICATE_HOLDER].status is UNCLEAR


@pytest.mark.parametrize("name", ["x" * 201, "a\0b"])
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
