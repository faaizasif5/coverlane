"""Finds the boxes of the industry's standard form by their usual places (ADR 29).

The form always has the same layout, but it can be printed smaller or moved. On a scan, many of its
labels are unreadable. The readable ones show where all the others and their boxes are.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations
from statistics import median

from coverlane.domain.document import Box, Line, Word

# The left and top of each label, in points on a page of the usual width. We measured them on
# public certificates.
_USUAL_WIDTH = 612
_LABELS: Sequence[tuple[re.Pattern[str], float, float]] = [
    (re.compile(words, re.I), left, top)
    for words, left, top in (
        (r"^important\b", 28, 100),
        (r"^producer\b", 22, 131),
        (r"insurer\(?s\)? aff", 369, 169),
        (r"\bnaic\b", 557, 170),
        (r"insurer ?a ?:", 309, 181),
        (r"^insured\b", 21, 191),
        (r"insurer ?b ?:", 309, 193),
        (r"insurer ?c ?:", 309, 205.5),
        (r"insurer ?d ?:", 309, 217.5),
        (r"insurer ?e ?:", 309, 229.5),
        (r"insurer ?f ?:", 309, 241.5),
        (r"^coverages\b", 22, 251),
        (r"certificate number", 158, 251),
        (r"revision number", 424.5, 251.5),
        (r"^this is to certify", 28, 262.5),
        (r"type of insurance", 75, 300),
        (r"policy number", 246.5, 301),
        (r"\blimits$", 499.5, 301),
        (r"commercial general", 53, 311),
        (r"each occurrence", 428, 313),
        (r"\bmed exp\b", 428, 337),
        (r"personal & adv", 428, 349),
        (r"general aggregate", 428, 361),
        (r"products - comp", 428, 373),
        (r"automobile liab", 38.5, 395),
        (r"single limit", 462, 393),
        (r"bodily injury \(per person", 428, 407),
        (r"bodily injury \(per acc", 428, 419),
        (r"umbrella liab", 53, 454.5),
        (r"excess liab", 53, 467),
        (r"workers'? comp", 37, 490),
        (r"e\.?l\.? each acc", 428, 505),
        (r"e\.?l\.? disease -? ?ea", 428, 517),
        (r"e\.?l\.? disease -? ?pol", 428, 529),
        (r"^description of operations ?/", 21, 574.5),
        (r"^certificate holder\b", 21, 659),
        (r"\bcancellation\b", 309, 659.5),
        (r"should any of", 316, 680.5),
        (r"authorized rep", 310, 719),
    )
]
# How far a label may be from its usual place. The rows of the limits are 12 apart.
_NEAR = 3
_FEWEST_LABELS = 6
# So many must be in the table, where the boxes are.
_FEWEST_IN_TABLE = 3
# They must be this far apart. Otherwise a small mistake grows on the way to a box.
_LEAST_HEIGHT = 200
# The form prints each label once or twice. A page with many more would take minutes.
_MOST_MATCHES = 100
# The form fills almost the whole width of a page, so it cannot be printed much larger.
_SCALES = (0.8, 1.1)
# Two labels can only show the size if they are not too close together, in height and in width.
_LEAST_DISTANCE = (60, 200)
# A scan can be a little wider or higher than the paper was.
_MOST_STRETCHED = 1.05
_MIDDLE = _USUAL_WIDTH / 2
_TABLE = (305, 573)
_AFTER_REMARKS = 650

# The top and bottom of each policy's rows, from the start of its field names.
_ROWS: Mapping[str, tuple[float, float]] = {
    "general_liability_": (308, 390),
    "auto_liability_": (390, 452),
    "umbrella_": (452, 487),
    "workers_compensation_": (487, 534),
}


def _column(left: float, right: float) -> Mapping[str, Box]:
    return {policy: Box(left, top, right, bottom) for policy, (top, bottom) in _ROWS.items()}


LETTER = _column(14, 32)
ADDITIONAL_INSURED = _column(174, 193)
WAIVER = _column(193, 211)
NUMBER = _column(211, 322)
EFFECTIVE = _column(322, 376)
EXPIRY = _column(376, 427)


_FAR = 10_000
# The rows of all policies, with their headings.
TABLE = Box(0, 292, _USUAL_WIDTH, 573)
BELOW_TABLE = Box(-_FAR, 573, _FAR, _FAR)
INSURED = Box(12, 188, 306, 253)
# Below its label, up to the last line of the form.
HOLDER = Box(12, 668, 306, 750)
# Everything that we never read: the agent and its contact, the number and the notes above the
# table, the notice and the signature, and all margins. Fax lines and square codes are often there.
NOT_READ = (
    Box(-_FAR, -_FAR, _FAR, 168),
    Box(-_FAR, 168, 306, 188),
    Box(-_FAR, 253, _FAR, 293),
    Box(306, 656, _FAR, _FAR),
    Box(-_FAR, 750, _FAR, _FAR),
    Box(-_FAR, -_FAR, 12, _FAR),
    Box(601, -_FAR, _FAR, _FAR),
)


def _limit(middle: float) -> Box:
    return Box(505, middle - 6, 600, middle + 6)


GENERAL_EACH_OCCURRENCE = _limit(315.5)
GENERAL_AGGREGATE = _limit(364)
AUTO_LIMIT = _limit(397)
UMBRELLA_LIMIT = _limit(459)


def insurer_name(letter: str) -> Box:
    """Return the place of a company in the list of insurers, from A to F."""
    middle = 185 + 12.1 * "ABCDEF".index(letter)
    return Box(346, middle - 5, 548, middle + 5)


@dataclass(frozen=True)
class FormLayout:
    """Where the form is on a page: its size, and how far it is moved."""

    across: float
    down: float
    left: float
    top: float

    def words_in(self, area: Box, lines: Sequence[Line]) -> list[tuple[Line, tuple[Word, ...]]]:
        """Return the words whose middle is in the area of the usual form, with their lines."""
        found = [
            (line, tuple(word for word in line.words if self._is_in(area, word.box)))
            for line in lines
        ]
        return [(line, words) for line, words in found if words]

    def on_page(self, area: Box, width: float, height: float) -> Box:
        """Return the place on the page of an area of the usual form."""
        left, right = (
            min(max(self.left + self.across * side, 0), width) for side in (area.left, area.right)
        )
        top, bottom = (
            min(max(self.top + self.down * side, 0), height) for side in (area.top, area.bottom)
        )
        return Box(left, top, right, bottom)

    def _is_in(self, area: Box, box: Box) -> bool:
        left = ((box.left + box.right) / 2 - self.left) / self.across
        top = ((box.top + box.bottom) / 2 - self.top) / self.down
        return area.left <= left < area.right and area.top <= top < area.bottom


@dataclass(frozen=True)
class _Seen:
    """A label on the page, and where it usually is."""

    label: int
    left: float
    top: float
    usual_left: float
    usual_top: float


def find_layout(lines: Sequence[Line], width: float) -> FormLayout | None:
    """Return where the form is on the page, or None if its labels do not show that clearly.

    An older edition has some labels at the same places and others not, mostly in the table. If a
    page is tilted, the labels on one side do not agree with the other side. So most labels must
    agree in each part of the page.
    """
    seen = _labels_on(lines)
    if len(seen) > _MOST_MATCHES:
        return None
    best: list[_Seen] = []
    for pair in combinations(seen, 2):
        layout = _place(pair)
        if layout and all(
            _SCALES[0] <= scale * _USUAL_WIDTH / width <= _SCALES[1]
            for scale in (layout.across, layout.down)
        ):
            agreeing = [each for each in seen if _agrees(each, layout)]
            if _count(agreeing) > _count(best):
                best = agreeing

    tops = [each.usual_top for each in best]
    if _count(best) < _FEWEST_LABELS or max(tops) - min(tops) < _LEAST_HEIGHT:
        return None
    in_table = [each for each in seen if _TABLE[0] <= each.usual_top < _TABLE[1]]
    parts = (
        in_table,
        [each for each in seen if each.usual_top < _TABLE[0]],
        [each for each in seen if each.usual_left < _MIDDLE],
        [each for each in seen if each.usual_left >= _MIDDLE],
    )
    if _count([each for each in in_table if each in best]) < _FEWEST_IN_TABLE or any(
        2 * _count([each for each in part if each in best]) <= _count(part) for part in parts
    ):
        return None
    return _place(best)


def has_usual_end(
    layout: FormLayout, lines: Sequence[Line], *, after_remarks: bool = False
) -> bool:
    """Whether the part below the table, or only below the remarks, is where the layout says."""
    top = _AFTER_REMARKS if after_remarks else _TABLE[1]
    seen = [each for each in _labels_on(lines) if each.usual_top >= top]
    return 2 * _count([each for each in seen if _agrees(each, layout)]) > _count(seen)


def _labels_on(lines: Sequence[Line]) -> list[_Seen]:
    return [
        _Seen(number, word.box.left, word.box.top, left, top)
        for number, (label, left, top) in enumerate(_LABELS)
        for line in lines
        for match in label.finditer(line.text)
        for word in [line.words[line.text.count(" ", 0, match.start())]]
    ]


def _place(seen: Sequence[_Seen]) -> FormLayout | None:
    """Return the layout that fits these labels best, or None if they are too close together."""
    pairs = list(combinations(seen, 2))
    downs = [
        (other.top - one.top) / (other.usual_top - one.usual_top)
        for one, other in pairs
        if abs(other.usual_top - one.usual_top) >= _LEAST_DISTANCE[0]
    ]
    acrosses = [
        (other.left - one.left) / (other.usual_left - one.usual_left)
        for one, other in pairs
        if abs(other.usual_left - one.usual_left) >= _LEAST_DISTANCE[1]
    ]
    if not downs or not acrosses:
        return None
    across, down = median(acrosses), median(downs)
    if across <= 0 or not 1 / _MOST_STRETCHED <= down / across <= _MOST_STRETCHED:
        return None
    return FormLayout(
        across,
        down,
        median(each.left - across * each.usual_left for each in seen),
        median(each.top - down * each.usual_top for each in seen),
    )


def _agrees(seen: _Seen, layout: FormLayout) -> bool:
    return (
        abs(seen.left - layout.left - layout.across * seen.usual_left) < _NEAR * layout.across
        and abs(seen.top - layout.top - layout.down * seen.usual_top) < _NEAR * layout.down
    )


def _count(seen: Sequence[_Seen]) -> int:
    """Count the labels. A word such as "aggregate" can be on the page several times."""
    return len({each.label for each in seen})
