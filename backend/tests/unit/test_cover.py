"""What nobody needs to read is covered before a picture leaves the app."""

import pytest
from test_extraction import document

from coverlane.application.cover import areas_to_cover
from coverlane.domain.document import Box, Line, Word

WIDTH, HEIGHT = 612, 792
CONTACT = Box(400, 130, 560, 160)
SIGNATURE = Box(400, 715, 560, 735)
# A long name reaches almost to the middle.
HOLDER = Box(40, 700, 302, 710)
REMARKS = Box(40, 600, 560, 640)
INSURERS = Box(310, 172, 560, 230)


def line(number: int, top: float, text: str, left: float = 40) -> Line:
    words: list[Word] = []
    for word in text.split():
        words.append(Word(word, Box(left, top, left + 5 * len(word), top + 8)))
        left += 5 * len(word) + 3
    return Line(number, 1, tuple(words))


FORM = [
    line(1, 122, "this certificate does not confer rights to the certificate holder"),
    line(2, 170, "INSURER(S) AFFORDING COVERAGE NAIC #", left=320),
    line(3, 182, "INSURER A : Example Mutual", left=310),
    line(4, 638, "CERTIFICATE HOLDER CANCELLATION"),
    line(5, 670, "SHOULD ANY OF THE ABOVE BE CANCELLED BEFORE THE", left=310),
    line(6, 700, "AUTHORIZED REPRESENTATIVE", left=310),
]


def covers(areas: list[Box], wanted: Box) -> bool:
    return any(
        area.left <= wanted.left
        and area.top <= wanted.top
        and area.right >= wanted.right
        and area.bottom >= wanted.bottom
        for area in areas
    )


def touches(areas: list[Box], other: Box) -> bool:
    return any(
        area.left < other.right
        and area.right > other.left
        and area.top < other.bottom
        and area.bottom > other.top
        for area in areas
    )


@pytest.mark.parametrize(
    "unreadable",
    [
        pytest.param(set[int](), id="every label is readable"),
        pytest.param({2}, id="no heading of the insurers"),
        pytest.param({2, 3}, id="no insurers at all"),
        pytest.param({6}, id="no label of the signature"),
        pytest.param({5}, id="no notice above the signature"),
        pytest.param({1, 2, 3, 4, 5, 6}, id="nothing is readable"),
    ],
)
def test_the_contact_and_the_signature_are_covered(unreadable: set[int]) -> None:
    readable = [each for each in FORM if each.number not in unreadable]

    areas = areas_to_cover(readable, WIDTH, HEIGHT)

    assert covers(areas, CONTACT)
    assert covers(areas, SIGNATURE)
    assert not touches(areas, HOLDER)
    assert not touches(areas, REMARKS)
    assert not touches(areas, INSURERS)


def test_the_words_above_the_table_do_not_move_the_signature() -> None:
    """The form's first paragraph also has "authorized representative"."""
    first = line(7, 80, "BETWEEN THE ISSUING INSURER, AUTHORIZED REPRESENTATIVE OR PRODUCER")

    assert covers(areas_to_cover([first], WIDTH, HEIGHT), SIGNATURE)
    assert not touches(areas_to_cover([first], WIDTH, HEIGHT), INSURERS)


@pytest.mark.parametrize("label", [True, False])
def test_the_same_words_in_the_remarks_do_not_cover_them(label: bool) -> None:
    remark = line(8, 620, "Authorized representative services, before the cancellation")

    areas = areas_to_cover([*FORM[: 6 if label else 4], remark], WIDTH, HEIGHT)

    assert covers(areas, SIGNATURE)
    assert not touches(areas, REMARKS)


def test_a_signature_in_an_unusual_place_is_below_the_notice() -> None:
    notice = [
        line(1, 612, "SHOULD ANY OF THE ABOVE DESCRIBED POLICIES BE CANCELLED", left=275),
        line(2, 630, "ACCORDANCE WITH THE POLICY PROVISIONS.", left=275),
        line(3, 650, "AUTH0RlZED", left=273),
    ]

    areas = areas_to_cover(notice, WIDTH, HEIGHT)

    assert covers(areas, Box(273, 655, 560, 680))
    assert not touches(areas, Box(40, 612, 265, 622))


def test_the_notice_in_the_remarks_does_not_cover_them() -> None:
    remark = line(8, 620, "Notice is sent should any of these be cancelled.", left=265)

    areas = areas_to_cover([*FORM, remark], WIDTH, HEIGHT)

    assert covers(areas, SIGNATURE)
    assert not touches(areas, REMARKS)


def test_a_damaged_first_paragraph_is_not_the_list_of_insurers() -> None:
    lines = [line(1, 90, "BETWEEN THE ISSUING INSURER AUTHORIZED REPRESENTATIVE"), *FORM[3:]]

    assert covers(areas_to_cover(lines, WIDTH, HEIGHT), CONTACT)


def test_everything_grows_with_the_page() -> None:
    """Scanners often save a page of 1700 by 2200 points."""
    large = [
        Line(each.number, 1, tuple(Word(word.text, _times(3, word.box)) for word in each.words))
        for each in FORM
    ]

    areas = areas_to_cover(large, 3 * WIDTH, 3 * HEIGHT)

    assert covers(areas, _times(3, CONTACT))
    assert covers(areas, _times(3, SIGNATURE))
    assert not touches(areas, _times(3, INSURERS))


def _times(factor: float, box: Box) -> Box:
    return Box(factor * box.left, factor * box.top, factor * box.right, factor * box.bottom)


def test_a_certificate_at_the_top_of_a_longer_page_has_its_signature_covered() -> None:
    assert covers(areas_to_cover([], WIDTH, 1008), SIGNATURE)


@pytest.mark.parametrize(
    ("text", "private"),
    [
        ("Call (555) 010-4477 today", {1, 2}),
        ("Call 555-010-4477 today", {1}),
        ("Call 555-010-4477x12 or 555.010.4477 ext. 12", {1, 3}),
        ("Write to sam@example.com today", {2}),
        ("GL-100-2000 07/01/2026 1,000,000", set[int]()),
    ],
)
def test_phone_numbers_and_addresses_anywhere_are_covered(text: str, private: set[int]) -> None:
    words = line(1, 400, text).words

    areas = areas_to_cover([line(1, 400, text)], WIDTH, HEIGHT)

    assert {index for index, word in enumerate(words) if covers(areas, word.box)} == private


def test_an_empty_page_is_no_problem() -> None:
    assert areas_to_cover(document("").lines, WIDTH, HEIGHT)
