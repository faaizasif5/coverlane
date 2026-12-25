"""Finds what nobody needs to read, so it can be covered before a picture leaves the app (ADR 27).

If the layout of the standard form is known, that is everything except the boxes that we read
(ADR 29). Otherwise it is the agent's contact box and the signature. Their places are found by the
labels around them, and if a label is unreadable, the usual place is covered.
"""

import re
from collections.abc import Iterator, Sequence

from coverlane.application.form_layout import (
    HOLDER,
    INSURED,
    NOT_READ,
    TABLE,
    FormLayout,
    find_layout,
    has_usual_end,
)
from coverlane.domain.document import Box, Line

# Distances are in points on a page of the usual width, and grow with the page.
_USUAL_WIDTH = 612
# The contact box is this high and ends where the insurers start.
_CONTACT_HEIGHT = 62
_INSURERS = (
    (re.compile(r"aff.{1,4}ding", re.I), 0),
    (re.compile(r"\bnaic\b", re.I), 0),
    (re.compile(r"insurer ?a\b", re.I), 12),
    (re.compile(r"insurer ?b\b", re.I), 24),
    (re.compile(r"insurer ?c\b", re.I), 36),
)
# The last words above the contact box, and how far below them the insurers start.
_FIRST_PARAGRAPH = (re.compile(r"certificate holder", re.I), 48)
# The notice above the signature. Nothing in it is read, so it can be covered as well.
_NOTICE = re.compile(r"should ?any ?of|accordance ?with ?the ?policy ?prov", re.I)
_SIGNATURE = re.compile(r"auth.{1,4}zed", re.I)
# A page can be longer than the form, so these are parts of its width.
_USUAL_INSURERS = 0.28
_USUAL_SIGNATURE = 1.1
# Above this, the same words can be in the remarks.
_HIGHEST_SIGNATURE = 1.08
_MIDDLE = 0.65
_NOTICE_HEIGHT = 40
# The signature's side of the form starts here at the latest, and never before the first number.
_RIGHT_SIDE = 0.495
_EARLIEST_RIGHT_SIDE = 0.42
_LATEST_NOTICE = 0.6

_PRIVATE = re.compile(
    r"(?<![\w-])(?:\+?1[-. ]?)?\(?\d{3}\)?[-. /]{0,2}\d{3}[-. ]{1,2}\d{4}(?:(?![\w-])|x\d)"
    r"|\S*@\S*|\S+\.(?:com|net|org|gov|us)\b\S*",
    re.I,
)


# Recognized text can split a phone number anywhere, as in "71 6-010-4477".
_SPLIT_PHONE = re.compile(
    r"(?<![\w-])(?:\+?1[-. ]?)?(?:\( ?)?\d ?\d ?\d ?\)?[-. /]{0,3}"
    r"\d ?\d ?\d ?[-. ]{1,3}\d ?\d ?\d ?\d(?:(?![\w-])|x\d)"
)
_ATTENTION = re.compile(r"\b(?:attn|attention)\b.*", re.I)
# A company's name can have the word "attention". The certificate holder's is on the first line.
_SURE_ATTENTION = re.compile(r"\b(?:attn\b|attention ?:).*", re.I)


def areas_to_cover(lines: Sequence[Line], width: float, height: float) -> list[Box]:
    """Return every area to cover, in points of the page."""
    if (layout := find_layout(lines, width)) and has_usual_end(layout, lines):
        insured, holder = _parts_in(INSURED, lines, layout), _parts_in(HOLDER, lines, layout)
        return [
            *(layout.on_page(area, width, height) for area in NOT_READ),
            *_words_matching(_PRIVATE, lines),
            # In the table, it could be a part of a policy number.
            *_words_matching(_SPLIT_PHONE, _outside_the_table(lines, layout)),
            # The lines above and below are close, and one of them is the name that we read.
            *_words_matching(_SURE_ATTENTION, [*insured, *holder[:1]], above=0),
            *_words_matching(_ATTENTION, holder[1:], above=0),
        ]
    insurers = _start_of_insurers(lines, width)
    contact_height = _CONTACT_HEIGHT * width / _USUAL_WIDTH
    return [
        Box(0.46 * width, insurers - contact_height, width, insurers - 1),
        _signature(lines, width, height),
        *_words_matching(_PRIVATE, lines),
    ]


def _parts_in(area: Box, lines: Sequence[Line], layout: FormLayout) -> list[Line]:
    return [Line(line.number, line.page, words) for line, words in layout.words_in(area, lines)]


def _outside_the_table(lines: Sequence[Line], layout: FormLayout) -> list[Line]:
    in_table = {line.number for line, _ in layout.words_in(TABLE, lines)}
    return [line for line in lines if line.number not in in_table]


def _start_of_insurers(lines: Sequence[Line], width: float) -> float:
    above = [line for line in lines if _top(line) < _MIDDLE * width]
    for label, distance in _INSURERS:
        if found := [_top(line) for line in above if label.search(line.text)]:
            return found[0] - distance * width / _USUAL_WIDTH
    label, distance = _FIRST_PARAGRAPH
    if found := [_top(line) for line in above if label.search(line.text)]:
        return found[-1] + distance * width / _USUAL_WIDTH
    return _USUAL_INSURERS * width


def _signature(lines: Sequence[Line], width: float, height: float) -> Box:
    """Return everything from the notice above the signature to the end of the page."""
    notices = [
        word.box
        for line in lines
        for index, word in enumerate(line.words)
        if _EARLIEST_RIGHT_SIDE * width < word.box.left < _LATEST_NOTICE * width
        and word.box.top > _MIDDLE * width
        and _NOTICE.match(" ".join(each.text for each in line.words[index:]))
    ]
    left = _RIGHT_SIDE * width
    if not notices:
        return Box(left, min(_start_of_signature(lines, width), height), width, height)
    # The remarks above can have the same words, so the lowest lines count.
    lowest = max(box.top for box in notices)
    notice = [box for box in notices if lowest - box.top < _NOTICE_HEIGHT * width / _USUAL_WIDTH]
    top, notice_left = min(box.top for box in notice), min(box.left for box in notice)
    return Box(min(left, notice_left - 4), top, width, height)


def _start_of_signature(lines: Sequence[Line], width: float) -> float:
    found = [_top(line) for line in lines if _SIGNATURE.search(line.text)]
    # A signature can reach a little above its label.
    starts = [top - 4 for top in found if top > _HIGHEST_SIGNATURE * width]
    return starts[0] if starts else _USUAL_SIGNATURE * width


def _words_matching(
    private: re.Pattern[str], lines: Sequence[Line], above: float = 2
) -> Iterator[Box]:
    for line in lines:
        for found in private.finditer(line.text):
            first = line.text.count(" ", 0, found.start())
            last = line.text.count(" ", 0, found.end())
            for word in line.words[first : last + 1]:
                box = word.box
                yield Box(box.left - 2, box.top - above, box.right + 2, box.bottom + above)


def _top(line: Line) -> float:
    return min((word.box.top for word in line.words), default=0)
