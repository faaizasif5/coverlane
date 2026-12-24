"""Compares what a model copied from a picture with the text behind it (ADR 27).

Both can be wrong, but rarely in the same way. A value is found only if the text fits it, in the
place where the form has it. Everything else that was copied is for a person to compare.
"""

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from functools import cached_property

from coverlane.application.boxes import POLICY_FIELDS, Boxes
from coverlane.application.evidence import (
    DATES,
    LABELS,
    LIMITS,
    Match,
    accept,
    fields_left_out,
    looks_like_date,
    runs,
    text_of,
)
from coverlane.application.policies import POLICIES, policies_named
from coverlane.application.standard_form import FormPage, Mark, split_pages
from coverlane.domain.certificate import (
    ExtractedField,
    FieldName,
    FieldStatus,
    FieldValue,
    parse_value,
)
from coverlane.domain.document import Document, Line, Word

type _Run = tuple[Word, ...]
type _Values = Mapping[FieldName, Sequence[FieldValue]]
type _Matches = dict[FieldName, list[Match]]

# In points. A policy's number and dates are on one row, but not always at the same height.
_SAME_ROW = 16
# The shortest policy on the form is about 40 high.
_BESIDE_NAME = 30
# Words of the same box are closer together than this.
_NEXT_BOX = 6
# How much of a policy number must be the same to find its row.
_SIMILAR = 0.7
# Two rows can have the same number. Then their places fit it equally well.
_EQUALLY_SIMILAR = 0.02
_MOST_WORDS = {"number": 4, "date": 3, "limit": 2, "insurer": 9, "name": 12}

_TABLE = re.compile(r"type of insurance|policy number", re.I)
_REMARKS = re.compile(r"description of op\w*\s*/|operations\s*/|locations|vehicles", re.I)
_HOLDER = re.compile(r"certificate holder\W*(cancellation\W*)?$", re.I)
# Where the remarks start if no label is readable, as a part of the text's height.
_USUAL_REMARKS = 0.66
_INSURER = re.compile(r"INSURER\s?([A-F])\b")

# The form always prints its limits in the same order.
_GENERAL_AGGREGATE = re.compile(r"gen\S{0,4}l? agg|eral agg", re.I)
_SINGLE_LIMIT = re.compile(r"single|combined", re.I)
_OCCURRENCE = re.compile(r"occur+[a-z]{0,2}n", re.I)
_OTHER_LIMIT = re.compile(
    r"rented|premis|med exp|personal|product|comp/op|bodily|property|disease|accident\)|person\)",
    re.I,
)
_AFTER_GENERAL = re.compile(r"product|comp/op|bodily", re.I)


def compare(boxes: Boxes, document: Document, page: int) -> dict[FieldName, ExtractedField]:
    """Return every field. The boxes were copied from a picture of the given page."""
    return _Comparison(boxes, document, page).fields()


@dataclass(frozen=True)
class _Comparison:
    boxes: Boxes
    document: Document
    page: int

    def fields(self) -> dict[FieldName, ExtractedField]:
        seen: _Matches = {name: [] for name in FieldName}
        for policy in POLICIES:
            seen |= self._policy(policy)
        seen |= self._limits() | self._names()
        doubtful = fields_left_out(seen, self._free_text) & (DATES | LIMITS)
        return {
            name: self._answer(name)
            if name in LABELS
            else self._field(name, seen[name], name in doubtful)
            for name in FieldName
        }

    def _field(self, name: FieldName, seen: list[Match], is_doubtful: bool) -> ExtractedField:
        values = self._values[name]
        if len({_plain(value) for value in values}) > 1:
            return ExtractedField(FieldStatus.UNCLEAR)
        if not values:
            is_missing = name.startswith(POLICIES) and not self._may_be_stated(name)
            return ExtractedField(FieldStatus.MISSING if is_missing else FieldStatus.UNCLEAR)
        if seen and not is_doubtful:
            return accept(seen[0])
        return self._unconfirmed(name, values[0], seen)

    def _unconfirmed(
        self, name: FieldName, value: FieldValue, seen: Sequence[Match]
    ) -> ExtractedField:
        """Show where to look, if the place is known. For a number, the text there differs."""
        places = list(seen)
        if name.endswith("_policy_number") and not places:
            places = [Match(value, line, [run]) for line, run in self._row_of(name)]
        evidence = accept(places[0]).evidence if places else None
        return ExtractedField(FieldStatus.UNCONFIRMED, value, evidence)

    def _may_be_stated(self, name: FieldName) -> bool:
        """Whether the policy is on the certificate, although the model gave no value for it."""
        policy = next(each for each in POLICIES if name.startswith(each))
        copied = any(
            values
            for other, values in self._values.items()
            # An insurer alone is not a policy.
            if other.startswith(policy) and not other.endswith("_insurer")
        )
        return copied or len(self._all_forms) > 1 or policy in self._policies_with_dates

    def _answer(self, name: FieldName) -> ExtractedField:
        """Read a yes/no field, which is a letter in a column, or a sentence in the remarks."""
        values = self._values[name]
        marks = [mark for form in self._forms for mark in form.marks()[name]]
        is_mentioned = any(LABELS[name].search(line.text) for line in self._free_text)
        if len(set(values)) > 1:
            return ExtractedField(FieldStatus.UNCLEAR)
        if not values:
            is_missing = not is_mentioned and not marks
            return ExtractedField(FieldStatus.MISSING if is_missing else FieldStatus.UNCLEAR)
        told = getattr(self.boxes.remarks, name.value)
        fits = {mark.value for mark in marks} == set(values) and (not is_mentioned or bool(told))
        if fits:
            return accept(_match_of(marks[0]))
        return ExtractedField(FieldStatus.UNCONFIRMED, values[0])

    def _policy(self, policy: str) -> _Matches:
        number, insurer = FieldName(f"{policy}policy_number"), FieldName(f"{policy}insurer")
        effective, expiry = FieldName(f"{policy}effective_date"), FieldName(f"{policy}expiry_date")
        seen: _Matches = {name: [] for name in (number, insurer, effective, expiry)}
        for line, run in self._row_of(number):
            row = [each for each in self._table if abs(_top(each) - _top(line)) <= _SAME_ROW]
            value = self._values[number][0]
            if _plain(text_of(run)) == _plain(value):
                seen[number] = [Match(value, line, [run])]
            for name in (effective, expiry):
                seen[name] = self._dates(name, row, run[0].box.left)
            if self._is_wrong_order(seen[effective], seen[expiry]):
                seen[effective] = seen[expiry] = []
            seen[insurer] = self._insurers(insurer, row)
        return seen

    def _row_of(self, number: FieldName) -> list[tuple[Line, _Run]]:
        """Return the place whose text is most like the policy's number, or nothing."""
        values = self._values[number]
        if len({_plain(value) for value in values}) != 1:
            return []
        wanted = _plain(values[0])
        places = sorted(
            (
                (_likeness(wanted, _plain(text_of(run))), -_top(line), line, run)
                for line in self._table
                for run in _all_runs(line, "number")
            ),
            key=lambda place: place[:2],
            reverse=True,
        )
        if not places or places[0][0] < _SIMILAR:
            return []
        kinds = [
            POLICY_FIELDS.get(row.kind)
            for row in self.boxes.rows
            if row.policy_number and _plain(row.policy_number) == wanted
        ]
        if len(kinds) < 2:
            return [places[0][2:]]
        # Policies can share a number. Their rows are in the same order in the picture.
        spots: list[tuple[Line, _Run]] = []
        for likeness, _, line, run in places:
            is_new = all(abs(_top(line) - _top(other)) > _SAME_ROW for other, _ in spots)
            if is_new and likeness >= places[0][0] - _EQUALLY_SIMILAR:
                spots.append((line, run))
        if len(spots) != len(kinds):
            return []
        spots.sort(key=lambda spot: _top(spot[0]))
        return [spots[kinds.index(number.removesuffix("policy_number"))]]

    def _dates(self, name: FieldName, row: Sequence[Line], left: float) -> list[Match]:
        return [
            Match(value, line, [run])
            for value in self._values[name][:1]
            for line in row
            for run in _all_runs(line, "date")
            # Dates are on the right of the number, which can look like one.
            if run[0].box.left > left
            and (parse_value(name, text_of(run)) == value or _fits_date(value, text_of(run)))
        ]

    def _is_wrong_order(self, effective: Sequence[Match], expiry: Sequence[Match]) -> bool:
        """The effective date is always on the left."""
        if not effective or not expiry or effective[0].value == expiry[0].value:
            return False
        return max(map(_left, effective)) >= min(map(_left, expiry))

    def _insurers(self, name: FieldName, row: Sequence[Line]) -> list[Match]:
        """Find the company, if the policy's row has the same letter as the list of insurers."""
        found: list[Match] = []
        for value in self._values[name][:1]:
            wanted = {
                letter
                for letter, company in self.boxes.insurers.items()
                if company and _plain(company) == _plain(value)
            }
            found = self._names_on_page(value, "insurer")
            on_row = {line.words[0].text for line in row} & set("ABCDEF")
            listed = {letter[1] for match in found if (letter := _INSURER.search(match.line.text))}
            if not on_row or not on_row | listed <= wanted:
                return []
        return found

    def _limits(self) -> _Matches:
        """Find each limit by its label. The umbrella's are after the general and auto limits."""
        seen: _Matches = {name: [] for name in LIMITS}
        is_after_general = False
        for line in self._table:
            name = None
            if _GENERAL_AGGREGATE.search(line.text):
                name, is_after_general = FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT, True
            elif _SINGLE_LIMIT.search(line.text):
                name, is_after_general = FieldName.AUTO_LIABILITY_LIMIT, True
            elif _OTHER_LIMIT.search(line.text):
                is_after_general |= bool(_AFTER_GENERAL.search(line.text))
            elif _OCCURRENCE.search(line.text):
                name = (
                    FieldName.UMBRELLA_LIMIT
                    if is_after_general
                    else FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT
                )
            if name:
                seen[name] += [
                    Match(value, line, [run])
                    for value in self._values[name][:1]
                    for run in _all_runs(line, "limit")
                    if _fits_amount(value, text_of(run))
                ]
        return seen

    def _names(self) -> _Matches:
        return {
            name: [
                match
                for value in self._values[name][:1]
                for match in self._names_on_page(value, "name")
            ]
            for name in (FieldName.INSURED_NAME, FieldName.CERTIFICATE_HOLDER)
        }

    def _names_on_page(self, value: FieldValue, kind: str) -> list[Match]:
        return [
            Match(value, line, [run])
            for line in self._lines
            for run in _all_runs(line, kind)
            if _plain(text_of(run)) == _plain(value) and _is_whole_box(run, line)
        ]

    @cached_property
    def _values(self) -> _Values:
        return self.boxes.values()

    @cached_property
    def _lines(self) -> list[Line]:
        return [line for line in self.document.lines if line.page == self.page]

    @cached_property
    def _all_forms(self) -> list[FormPage]:
        return split_pages(self.document)[0]

    @cached_property
    def _forms(self) -> list[FormPage]:
        return [form for form in self._all_forms if form.headings[0].page == self.page]

    @cached_property
    def _policies_with_dates(self) -> set[str]:
        """Return the policies with a date beside their name, whatever the model says."""
        found: set[str] = set()
        for form in self._forms:
            rows = list(form.rows())
            for named, _ in rows:
                dated = any(
                    # Further below, it can be the row of a policy that we do not check.
                    0 <= _top(line) - _top(named) <= _BESIDE_NAME and _has_date(line)
                    for line, _ in rows
                )
                found |= policies_named(named.text) if dated else set()
        return found

    @cached_property
    def _remarks_start(self) -> int:
        """On a scan the label can be unreadable, so this is less strict than a FormPage."""
        lowest = max(map(_top, self._lines), default=0)
        labels = [i for i, line in enumerate(self._lines) if _REMARKS.search(line.text)]
        low = [i for i, line in enumerate(self._lines) if _top(line) > _USUAL_REMARKS * lowest]
        return (labels or low or [len(self._lines)])[0]

    @cached_property
    def _table(self) -> list[Line]:
        """The rows of the policies, between their headings and the remarks."""
        above = self._lines[: self._remarks_start]
        headings = [index for index, line in enumerate(above) if _TABLE.search(line.text)]
        return above[headings[0] + 1 if headings else 1 :]

    @cached_property
    def _free_text(self) -> list[Line]:
        """The remarks and all other pages. A policy can be contradicted there."""
        below = self._lines[self._remarks_start :]
        ends = [index for index, line in enumerate(below) if _HOLDER.search(line.text)]
        remarks = below[: ends[-1]] if ends else below
        other_forms = [line for form in self._all_forms for line in form.remarks]
        elsewhere = [*split_pages(self.document)[1], *other_forms]
        return remarks + [line for line in elsewhere if line.page != self.page]


def _match_of(mark: Mark) -> Match:
    return Match(mark.value, mark.line, [(mark.word,)])


def _has_date(line: Line) -> bool:
    return any(looks_like_date(line.words, index) for index in range(len(line.words)))


def _all_runs(line: Line, kind: str) -> list[_Run]:
    return [run for size in range(1, _MOST_WORDS[kind] + 1) for run in runs(line, size)]


def _is_whole_box(run: _Run, line: Line) -> bool:
    """Whether no word of the same box is before or after the run."""
    first = next(
        index for index in range(len(line.words)) if line.words[index : index + len(run)] == run
    )
    before, after = line.words[:first], line.words[first + len(run) :]
    starts = (
        not before
        or run[0].box.left - before[-1].box.right > _NEXT_BOX
        or before[-1].text.rstrip().endswith((":", ";"))
    )
    return starts and (not after or after[0].box.left - run[-1].box.right > _NEXT_BOX)


def _likeness(wanted: str, text: str) -> float:
    return SequenceMatcher(None, _strokes(wanted), _strokes(text)).ratio()


def _fits_date(value: FieldValue, text: str) -> bool:
    if not isinstance(value, date):
        return False
    written = {
        f"{month}/{day}/{year}"
        for month in (value.month, f"{value.month:02}")
        for day in (value.day, f"{value.day:02}")
        for year in (value.year, f"{value.year % 100:02}")
    }
    return _strokes(text) in {_strokes(each) for each in written}


def _fits_amount(value: FieldValue, text: str) -> bool:
    # Recognized text has S for $ and O for 0.
    return re.sub(r"[oOQ]", "0", re.sub(r"[\s$sS,.]", "", text)) == str(value)


def _strokes(text: str) -> str:
    """Write the characters that text recognition confuses in the same way: 1, I and /, or 0 and O.

    All others must be the same.
    """
    text = re.sub(r"[oOQ]", "0", re.sub(r"[\s$,.]", "", text))
    return re.sub(r"[1liIt!|/]", "|", text)


def _plain(value: FieldValue) -> str:
    return re.sub(r"[\W_]", "", str(value)).casefold()


def _top(line: Line) -> float:
    return min(word.box.top for word in line.words)


def _left(match: Match) -> float:
    return match.copies[0][0].box.left
