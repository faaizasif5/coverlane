"""If the layout of the form is known, everything except the boxes we read is covered (ADR 29)."""

import pytest

from coverlane.application import form_layout
from coverlane.application.cover import areas_to_cover
from coverlane.application.form_layout import FormLayout, find_layout
from coverlane.domain.document import Box, Line
from tests.scans import FORM_PAGE, Page, changed, lines_of
from tests.unit.test_cover import covers, touches

WIDTH, HEIGHT = 612, 792
READ = [
    *form_layout.LETTER.values(),
    *form_layout.ADDITIONAL_INSURED.values(),
    *form_layout.WAIVER.values(),
    *form_layout.EFFECTIVE.values(),
    *form_layout.EXPIRY.values(),
    form_layout.GENERAL_EACH_OCCURRENCE,
    form_layout.GENERAL_AGGREGATE,
    form_layout.AUTO_LIMIT,
    form_layout.UMBRELLA_LIMIT,
    *map(form_layout.insurer_name, "ABCDEF"),
]


def covered(page: Page, top: int, scale: float = 1) -> list[str]:
    """Return the covered words in the row of the page."""
    lines = lines_of(page, scale=scale)
    areas = areas_to_cover(lines, scale * WIDTH, scale * HEIGHT)
    return [
        word.text
        for line in lines
        for word in line.words
        if round(line.words[0].box.top / scale) == top and covers(areas, word.box)
    ]


@pytest.mark.parametrize("scale", [1, 1700 / 612])
@pytest.mark.parametrize(
    ("top", "texts", "expected"),
    [
        pytest.param(4, {30: "Fax from 5550104477"}, ["Fax", "from", "5550104477"], id="fax line"),
        pytest.param(142, {}, ["Harbor", "Example", "Agency"], id="the agent"),
        pytest.param(142, {330: "Sam Sample"}, None, id="the contact"),
        pytest.param(264, {60: "Sam Sample"}, ["Sam", "Sample"], id="above the table"),
        pytest.param(400, {1: "s1"}, ["s1"], id="the left margin"),
        pytest.param(400, {606: "s"}, ["s"], id="the right margin"),
        pytest.param(730, {400: "Sam Sample"}, ["Sam", "Sample"], id="the signature"),
        pytest.param(770, {30: "Sam Sample"}, ["Sam", "Sample"], id="below the form"),
    ],
)
def test_everything_that_we_do_not_read_is_covered(
    top: int, texts: dict[int, str], expected: list[str] | None, scale: float
) -> None:
    page = changed(top, texts, FORM_PAGE)

    all_words = [word for text in page[top].values() for word in text.split()]
    assert covered(page, top, scale) == (expected or all_words)


@pytest.mark.parametrize("scale", [0.88, 1, 1700 / 612])
def test_nothing_that_we_read_is_touched(scale: float) -> None:
    lines = lines_of(FORM_PAGE, scale=scale)
    width, height = max(scale, 1) * WIDTH, max(scale, 1) * HEIGHT

    layout = find_layout(lines, width)
    areas = areas_to_cover(lines, width, height)

    assert layout
    assert not any(touches(areas, layout.on_page(box, width, height)) for box in READ)
    names = {"Northwind", "LLC", "GL-SYN-1001", "WC-SYN-3003", "site.", "General", "Inc."}
    shown = {word.text for line in lines for word in line.words if not touches(areas, word.box)}
    assert names <= shown


@pytest.mark.parametrize("number", ["71 6-010-4477", "(71 6)010-4477", "716 -01 0-4477"])
def test_a_phone_number_that_was_split_is_covered_outside_the_table(number: str) -> None:
    for top in (600, 710):
        assert covered(changed(top, {30: f"Call {number}"}, FORM_PAGE), top) == number.split()
    # There, it can be a part of a policy number.
    assert covered(changed(322, {214: number}, FORM_PAGE), 322) == []


def test_only_the_person_in_the_holders_box_is_covered() -> None:
    page = changed(700, {21: "Attn: Sam Sample"}, FORM_PAGE)
    page = changed(600, {21: "Attention to the roof"}, page)

    assert covered(page, 700) == ["Attn:", "Sam", "Sample"]
    assert covered(page, 600) == []


def test_without_a_layout_only_the_usual_places_are_covered() -> None:
    few: Page = {top: texts for top, texts in FORM_PAGE.items() if top in (142, 169, 197, 659)}
    lines: list[Line] = lines_of(few)

    assert find_layout(lines, WIDTH) is None
    assert covered(few, 142) == []
    assert covers(areas_to_cover(lines, WIDTH, HEIGHT), Box(400, 715, 560, 735))


def test_an_area_beside_the_page_is_empty() -> None:
    """The form can be cut off, and a picture cannot be drawn on from right to left."""
    area = FormLayout(1, 1, 0, 0).on_page(Box(700, 900, 800, 1000), WIDTH, HEIGHT)

    assert (area.left, area.top, area.right, area.bottom) == (WIDTH, HEIGHT, WIDTH, HEIGHT)
