"""The usual places on the standard form are found from the labels that can still be read."""

from dataclasses import replace

import pytest

from coverlane.application.form_layout import EXPIRY, FormLayout, find_layout
from coverlane.domain.document import Box, Line, Word
from tests.scans import FORM_PAGE, Page, lines_of

DAMAGED = "fE~~#1"


def damaged(page: Page, *, keep: int) -> Page:
    """Spoil every text except the first few labels of each part of the page."""
    tops = sorted(page)
    kept = {tops[index * (len(tops) - 1) // (keep - 1)] for index in range(keep)}
    return {
        top: texts if top in kept else dict.fromkeys(texts, DAMAGED) for top, texts in page.items()
    }


def _older(top: int) -> int:
    """Every row of the table is a little higher, as in an older edition."""
    return top if top < 302 else 300 + (top - 300) * 4 // 5


OLDER = {_older(top): texts for top, texts in FORM_PAGE.items()}
# Liability for employees.
E_L = {_older(top) for top in (505, 517, 529)}


def moved(
    lines: list[Line], scale: float = 1, left: float = 0, top: float = 0, down: float | None = None
) -> list[Line]:
    down = down or scale

    def place(box: Box) -> Box:
        return Box(
            box.left * scale + left,
            box.top * down + top,
            box.right * scale + left,
            box.bottom * down + top,
        )

    return [
        replace(line, words=tuple(Word(word.text, place(word.box)) for word in line.words))
        for line in lines
    ]


def is_near(layout: FormLayout | None, scale: float, left: float, top: float) -> bool:
    return (
        layout is not None
        and abs(layout.across - scale) < 0.01
        and abs(layout.down - scale) < 0.01
        and abs(layout.left - left) < 3
        and abs(layout.top - top) < 3
    )


@pytest.mark.parametrize(
    ("scale", "left", "top", "width"),
    [
        pytest.param(1, 0, 0, 612, id="usual"),
        pytest.param(0.88, 35, 40, 612, id="printed smaller"),
        pytest.param(0.96, 12, 230, 612, id="lower on a longer page"),
        pytest.param(2.7, 20, 30, 1700, id="saved larger"),
    ],
)
def test_a_form_is_found_at_any_place_and_size(
    scale: float, left: float, top: float, width: float
) -> None:
    layout = find_layout(moved(lines_of(FORM_PAGE), scale, left, top), width)

    assert is_near(layout, scale, left, top)


def test_most_labels_can_be_unreadable() -> None:
    assert is_near(find_layout(lines_of(damaged(FORM_PAGE, keep=9)), 612), 1, 0, 0)


def test_a_scan_can_be_a_little_higher_than_the_paper_but_not_much() -> None:
    a_little = find_layout(moved(lines_of(FORM_PAGE), 0.9, 30, 0, down=0.93), 612)

    assert a_little
    assert (round(a_little.across, 2), round(a_little.down, 2)) == (0.9, 0.93)
    assert find_layout(moved(lines_of(FORM_PAGE), 0.85, 30, 0, down=1), 612) is None


@pytest.mark.parametrize(
    "page",
    [
        pytest.param({}, id="nothing"),
        pytest.param(damaged(FORM_PAGE, keep=3), id="too few labels"),
        pytest.param(
            {top: texts for top, texts in FORM_PAGE.items() if top < 270}, id="only the upper part"
        ),
        pytest.param(OLDER, id="another edition"),
        pytest.param(
            {top: texts for top, texts in OLDER.items() if top not in E_L}, id="damaged edition"
        ),
        pytest.param(
            {top + 20 * (300 < top < 560): texts for top, texts in FORM_PAGE.items()}, id="table"
        ),
    ],
)
def test_without_enough_labels_that_agree_there_is_no_layout(page: Page) -> None:
    layout = find_layout(lines_of(page), 612)

    assert layout is None


def test_a_form_that_would_be_larger_than_its_page_is_another_edition() -> None:
    assert find_layout(moved(lines_of(FORM_PAGE), 1.2, -100, -80), 612) is None


def test_a_tilted_page_has_no_layout() -> None:
    tilted = [
        replace(
            line,
            words=tuple(
                Word(
                    word.text,
                    replace(
                        word.box,
                        top=word.box.top + word.box.left / 25,
                        bottom=word.box.bottom + word.box.left / 25,
                    ),
                )
                for word in line.words
            ),
        )
        for line in lines_of(FORM_PAGE)
    ]

    assert find_layout(tilted, 612) is None


def test_a_page_full_of_labels_is_not_searched() -> None:
    """It would take minutes, and no real page has so many."""
    many = [
        replace(line, number=1000 * copy + line.number)
        for copy in range(4)
        for line in moved(lines_of(FORM_PAGE), 1, 0, copy)
    ]

    assert find_layout(many, 612) is None


def test_a_box_has_the_words_whose_middle_is_inside() -> None:
    lines = moved(lines_of(FORM_PAGE), 0.9, 30, 40)
    layout = find_layout(lines, 612)

    assert layout
    [(line, words)] = layout.words_in(EXPIRY["general_liability_"], lines)
    assert [word.text for word in words] == ["06/30/2027"]
    assert line in lines
