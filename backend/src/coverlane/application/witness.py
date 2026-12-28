"""Compares what a model copied from a picture with the text behind it (ADR 27).

Both can be wrong, but rarely in the same way. A value is found only if the text fits it, in the
place where the form has it. Everything else that was copied is for a person to compare.
"""

import re
from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from functools import cache, cached_property

from coverlane.application import form_layout
from coverlane.application.boxes import POLICY_FIELDS, Boxes, RemarkAnswers
from coverlane.application.evidence import (
    DATES,
    LABELS,
    LIMITS,
    Match,
    accept,
    fields_left_out,
    limits_cut_off,
    looks_like_amount,
    looks_like_date,
    runs,
    text_of,
    whole_line,
)
from coverlane.application.form_layout import FormLayout, find_layout, insurer_name
from coverlane.application.policies import POLICIES, policies_named
from coverlane.application.standard_form import (
    OTHER_POLICY,
    FormPage,
    Mark,
    answer_at,
    split_pages,
)
from coverlane.domain.certificate import (
    ExtractedField,
    FieldName,
    FieldStatus,
    FieldValue,
    Reading,
    Remarks,
    parse_value,
)
from coverlane.domain.document import Box, Document, Line, Word

type _Run = tuple[Word, ...]
type _Values = Mapping[FieldName, Sequence[FieldValue]]
type _Matches = dict[FieldName, list[Match]]

# In points on a page of the usual width. All distances grow with the page.
_USUAL_WIDTH = 612
# A policy's number and dates are on one row, but not always at the same height.
_SAME_ROW = 16
# The shortest policy on the form is about 32 high.
_BESIDE_NAME = 28
# A policy that we do not check.
_OTHER = "other"
_WORKERS = POLICY_FIELDS["workers"]
# Words of the same box are closer together than this.
_NEXT_BOX = 6
# How much of a policy number must be the same to find its row.
_SIMILAR = 0.7
# Two rows can have the same number. Then their places fit it equally well.
_EQUALLY_SIMILAR = 0.02
# The shortest date, such as 7/1/26, is longer than most dirt on a scan.
_A_DATE = 5
_MOST_WORDS = {"number": 4, "date": 3, "limit": 4, "insurer": 9, "name": 12}

_TABLE = re.compile(r"type of insurance|policy number", re.I)
_REMARKS = re.compile(r"description of op\w*\s*/|operations\s*/|locations|vehicles", re.I)
# A row of the table can have a word such as "vehicles", but not this.
_WHOLE_LABEL = re.compile(r"description\w* of op\w*\s*/|operations\s*/\s*loc", re.I)
_HOLDER = re.compile(r"certificate holder\W*(cancellation\W*)?$", re.I)
# Where the remarks start if no label is readable, as a part of the text's height.
_USUAL_REMARKS = 0.66
_INSURED = re.compile(r"insured\W*", re.I)
_INSURER = re.compile(r"INSURER\s?([A-F])\b")

# Dates are read in the same way for each of their fields.
_ANY_DATE = FieldName.GENERAL_LIABILITY_EFFECTIVE_DATE

# The form always prints its limits in the same order.
_GENERAL_AGGREGATE = re.compile(r"gen\S{0,4}l? agg|eral agg", re.I)
_SINGLE_LIMIT = re.compile(r"single|combined", re.I)
_OCCURRENCE = re.compile(r"occur+[a-z]{0,2}n", re.I)
_OTHER_LIMIT = re.compile(
    r"rented|premis|med exp|personal|product|comp/op|bodily|property|disease|accident\)|person\)",
    re.I,
)
# The second line of "Workers compensation and employers' liability".
_EMPLOYERS = re.compile(r"\bemployer\S{0,3} ?liab", re.I)
# Recognized text has S for $, O for 0, and a period or space for a comma.
_PRINTED_AMOUNT = re.compile(r"[\s$sS]*(\d{1,3}(?: ?[,. ] ?\d{3})+|\d+)(?:\.\d\d)?[\s,.]*")
_AFTER_GENERAL = re.compile(r"product|comp/op|bodily", re.I)

# Each box of the form that has one date or one limit (ADR 29).
_BOXES: Mapping[FieldName, Box] = {
    **{FieldName(f"{policy}effective_date"): box for policy, box in form_layout.EFFECTIVE.items()},
    **{FieldName(f"{policy}expiry_date"): box for policy, box in form_layout.EXPIRY.items()},
    FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT: form_layout.GENERAL_EACH_OCCURRENCE,
    FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT: form_layout.GENERAL_AGGREGATE,
    FieldName.AUTO_LIABILITY_LIMIT: form_layout.AUTO_LIMIT,
    FieldName.UMBRELLA_LIMIT: form_layout.UMBRELLA_LIMIT,
}
_COLUMNS: Mapping[FieldName, Mapping[str, Box]] = {
    FieldName.ADDITIONAL_INSURED: form_layout.ADDITIONAL_INSURED,
    FieldName.WAIVER_OF_SUBROGATION: form_layout.WAIVER,
}
_NO_REMARKS = RemarkAnswers(additional_insured=None, waiver_of_subrogation=None)
# The number that insurers have on the form, if it touches the name.
_COMPANY_NUMBER = re.compile(r"\d{5}$")
# What follows the name of the holder, if the name does not go on.
_ADDRESS = re.compile(r"\d|^p\W*o\W*box\b|^att|^c\W?o\b|,\s*[a-z]{2}\W*$", re.I)
_A_WORD = re.compile(r"[^\W\d_]{3}")
# How far below the next line of a box is, which starts at about the same place.
_SAME_LINE, _NEXT_LINE = 3, 18
_SAME_LEFT = 12
# Nobody reads a longer list with care.
_MOST_REMARKS = 5


def compare(boxes: Boxes, document: Document, page: int) -> Reading:
    """Return every field. The boxes were copied from a picture of the given page."""
    return _Comparison(boxes, document, page).reading()


@dataclass(frozen=True)
class _Remark:
    """A line outside the table with a date or an amount."""

    line: Line
    # The dates and limits that it could change.
    fields: Set[FieldName]
    # Any of them could exist, although the table has none.
    policies: Set[str]


@dataclass(frozen=True)
class _Comparison:
    boxes: Boxes
    document: Document
    page: int

    def reading(self) -> Reading:
        seen: _Matches = {name: [] for name in FieldName}
        for policy in POLICIES:
            seen |= self._policy(policy)
        seen |= self._limits() | self._names()
        # A date that was seen, but does not count, still explains itself.
        explained = seen
        if self._layout:
            found = self._in_boxes(self._layout, seen) | self._insurers_by_letter(
                self._layout, seen
            )
            explained = {name: found.get(name) or matches for name, matches in seen.items()}
            seen = seen | found
        doubtful = {
            name
            for policy in POLICIES
            if self._has_another_date(policy, explained)
            for name in FieldName
            if name.startswith(policy) and name not in LIMITS
        }
        doubtful |= {name for name in LIMITS if self._lacks_a_limit(name)} | limits_cut_off(seen)
        if any(self._goes_on_below(match) for match in seen[FieldName.CERTIFICATE_HOLDER]):
            doubtful.add(FieldName.CERTIFICATE_HOLDER)
        with_dates = self._policies_with_dates
        remarks: list[_Remark] = []
        for line in self._free_text:
            remark = self._remark(line, seen)
            if line.number not in self._outside_table:
                doubtful |= remark.fields
                with_dates = with_dates | remark.policies
            elif remark.fields or remark.policies:
                remarks.append(remark)
        fields = self._fields(
            seen,
            doubtful.union(*(remark.fields for remark in remarks)),
            with_dates.union(*(remark.policies for remark in remarks)),
        )
        if not remarks:
            return Reading(fields)
        settled = self._fields(seen, doubtful, with_dates)
        return Reading(fields, _open_remarks(remarks, fields, settled))

    def _fields(
        self, seen: _Matches, doubtful: Set[FieldName], with_dates: Set[str]
    ) -> dict[FieldName, ExtractedField]:
        stated = tuple(policy for policy in POLICIES if self._may_be_stated(policy, with_dates))
        return {
            name: self._answer(name)
            if name in LABELS
            else self._field(name, seen[name], name in doubtful, name.startswith(stated))
            for name in FieldName
        }

    def _field(
        self, name: FieldName, seen: list[Match], is_doubtful: bool, may_be_stated: bool
    ) -> ExtractedField:
        values = self._values[name]
        if len({_plain(value) for value in values}) > 1:
            return ExtractedField(FieldStatus.UNCLEAR)
        if not values:
            is_missing = name.startswith(POLICIES) and not may_be_stated
            return ExtractedField(FieldStatus.MISSING if is_missing else FieldStatus.UNCLEAR)
        if seen and not is_doubtful:
            return accept(seen[0])
        return self._unconfirmed(name, values[0], seen)

    def _unconfirmed(
        self, name: FieldName, value: FieldValue, seen: Sequence[Match]
    ) -> ExtractedField:
        """Show where to look, if the place is known."""
        places = list(seen)
        if name.endswith("_policy_number") and not places:
            policy = name.removesuffix("policy_number")
            for line, run in self._row_of(name):
                box = list(run)
                if self._is_number_of(policy, line, run):
                    # The number alone would look like a match.
                    box += self._beside_number(policy, line, run)
                shown = tuple(word for each in self._lines for word in each.words if word in box)
                places.append(Match(value, line, [shown]))
        evidence = accept(places[0]).evidence if places else None
        return ExtractedField(FieldStatus.UNCONFIRMED, value, evidence)

    def _lacks_a_limit(self, name: FieldName) -> bool:
        """Whether the model copied this limit for only some of several policies of one kind."""
        policy = next(policy for policy in POLICIES if name.startswith(policy))
        numbers = self._values[FieldName(f"{policy}policy_number")]
        differ = len({_plain(number) for number in numbers}) > 1
        return differ and len(self._values[name]) < len(numbers)

    def _may_be_stated(self, policy: str, with_dates: Set[str]) -> bool:
        """Whether the certificate has the policy, although the model skipped some or all of it."""
        copied = any(
            values
            for name, values in self._values.items()
            # An insurer alone is not a policy.
            if name.startswith(policy) and not name.endswith("_insurer")
        )
        return copied or len(self._all_forms) > 1 or policy in with_dates

    def _answer(self, name: FieldName) -> ExtractedField:
        """Read a yes/no field, which is a letter in a column, or a sentence in the remarks."""
        values = self._values[name]
        marks = [mark for form in self._forms for mark in form.marks()[name]]
        fits_rows = True
        if self._layout and not any(name in form.columns() for form in self._forms):
            marks, fits_rows = self._marks_in_column(self._layout, name)
        # A sentence can take two lines, and end like the label of the holder.
        remarks = " ".join(line.text for line in self._lines_below_table)
        is_in_remarks = LABELS[name].search(remarks) is not None
        is_mentioned = is_in_remarks or any(
            LABELS[name].search(line.text) for line in self._free_text
        )
        if len(set(values)) > 1:
            return ExtractedField(FieldStatus.UNCLEAR)
        if not values:
            is_missing = not is_mentioned and not marks
            return ExtractedField(FieldStatus.MISSING if is_missing else FieldStatus.UNCLEAR)
        if values[0] and not self._values_of_rows[name] and not is_in_remarks:
            # The model also says "yes" for remarks that say nothing about it (ADR 30).
            return ExtractedField(FieldStatus.UNCLEAR)
        told = getattr(self.boxes.remarks, name.value)
        # A letter in the column says nothing about an answer that came only from the remarks.
        in_column = {mark.value for mark in marks} == set(self._values_of_rows[name])
        if marks and in_column and fits_rows and (not is_mentioned or told):
            return accept(_match_of(marks[0]))
        return ExtractedField(FieldStatus.UNCONFIRMED, values[0])

    def _policy(self, policy: str) -> _Matches:
        number, insurer = FieldName(f"{policy}policy_number"), FieldName(f"{policy}insurer")
        effective, expiry = FieldName(f"{policy}effective_date"), FieldName(f"{policy}expiry_date")
        seen: _Matches = {name: [] for name in (number, insurer, effective, expiry)}
        for line, run in self._row_of(number):
            if policy not in (self._policy_of_line.get(line.number) or {policy}):
                # The model copied another policy's row.
                continue
            row = [
                each
                for each in self._table
                if abs(_top(each) - _top(line)) <= _SAME_ROW * self._scale
            ]
            is_number = self._is_number_of(policy, line, run)
            if is_number and not self._beside_number(policy, line, run):
                seen[number] = [Match(self._values[number][0], line, [run])]
            starts, ends = (self._dates(name, row, run[0].box.left) for name in (effective, expiry))
            # The effective date is on the left. Otherwise one date could confirm both.
            dates = {
                word.box.left
                for each in row
                for index, word in enumerate(each.words)
                # A number can look like a date.
                if looks_like_date(each.words, index) and word.box.left > run[-1].box.left
            }
            dates |= {_left(match) for match in starts + ends}
            gap = _NEXT_BOX * self._scale
            seen[effective] = [each for each in starts if max(dates) - _left(each) > gap]
            seen[expiry] = [each for each in ends if _left(each) - min(dates) > gap]
            seen[insurer] = self._insurers(insurer, row)
        return seen

    def _is_number_of(self, policy: str, line: Line, run: _Run) -> bool:
        """Whether this is the policy's number, whatever else is beside it."""
        value = self._values[FieldName(f"{policy}policy_number")][0]
        is_own_row = policy in (self._policy_of_line.get(line.number) or {policy})
        return is_own_row and _plain(text_of(run)) == _plain(value)

    def _beside_number(self, policy: str, line: Line, run: _Run) -> list[Word]:
        """Return what else is in the box, such as the rest of the number or a second one."""
        in_box = (
            self._words_of_policy(self._layout, policy, form_layout.NUMBER[policy], in_row=False)
            if self._layout
            else []
        )
        others = [word for _, words in in_box for word in words if _plain(word.text)]
        others += _beside(run, line, _NEXT_BOX * self._scale)
        return [word for word in others if word not in run]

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
            is_new = all(
                abs(_top(line) - _top(other)) > _SAME_ROW * self._scale for other, _ in spots
            )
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
            if run[0].box.left > left and _fits_date(value, text_of(run))
        ]

    def _has_another_date(self, policy: str, seen: _Matches) -> bool:
        """Whether the policy's rows have more dates than were copied, so one row was skipped."""
        explained = {
            (match.line.number, word)
            for name in DATES
            for match in seen[name]
            for run in match.copies
            for word in run
        }
        texts = {text for row in self.boxes.rows for text in (row.effective, row.expiry) if text}
        copied = [value for text in texts if (value := parse_value(_ANY_DATE, text))]
        numbers = {
            word
            for line, run in self._row_of(FieldName(f"{policy}policy_number"))
            if self._is_number_of(policy, line, run)
            for word in run
        }
        others = [
            word
            for line in self._table
            if self._policy_of_line.get(line.number) == {policy}
            for index, word in enumerate(line.words)
            if looks_like_date(line.words, index)
            and (line.number, word) not in explained
            and word not in numbers
            and not any(_fits_date(value, word.text) for value in copied)
        ]
        # A date that was copied but not recognized is one of them.
        names = [FieldName(f"{policy}effective_date"), FieldName(f"{policy}expiry_date")]
        return len(others) > sum(1 for name in names if self._values[name] and not seen[name])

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
                is_after_general = True
                # An amount on such a line can belong to the other label.
                if not _OTHER_LIMIT.search(line.text):
                    name = FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT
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

    def _in_boxes(self, layout: FormLayout, seen: _Matches) -> _Matches:
        """Find dates and limits in their own boxes, whose labels can be unreadable.

        What was found by a label does not count if it is in another box, or only a part of what is
        in its box.
        """
        found: _Matches = {}
        for name, area in _BOXES.items():
            by_label = [
                match
                for match in seen[name]
                for _, words in layout.words_in(area, [match.line])
                if _numbers(words) == _numbers(match.copies[0])
            ]
            found[name] = by_label or [
                match
                for value in self._values[name][:1]
                for match in self._only_value_in(layout, name, area, value)
            ]
        return found

    def _only_value_in(
        self, layout: FormLayout, name: FieldName, area: Box, value: FieldValue
    ) -> list[Match]:
        """Return the place of the value, unless the box has anything else that could be one."""
        policy = next(policy for policy in POLICIES if name.startswith(policy))
        in_box = self._words_of_policy(layout, policy, area, in_row=name in DATES)
        kind, fits = ("date", _fits_date) if name in DATES else ("limit", _fits_amount)
        others = [word for _, words in in_box for word in _numbers(words)]
        if name in DATES:
            # Such as "continuous", or a date without any readable number.
            others += [word for _, words in in_box for word in words if len(word.text) >= _A_DATE]
        return [
            Match(value, line, [run])
            for line, words in in_box
            for run in _all_runs(Line(line.number, line.page, words), kind)
            if all(word in run for word in others) and fits(value, text_of(run))
        ][:1]

    def _words_of_policy(
        self, layout: FormLayout, policy: str, area: Box, *, in_row: bool
    ) -> list[tuple[Line, _Run]]:
        """Return the words in the area, except beside the name of another policy.

        Two policies of one kind can be in it. So if the place of the number is known, only the
        words in its row count, unless the area is a single row anyway.
        """
        tops = [_top(line) for line, _ in self._row_of(FieldName(f"{policy}policy_number"))]
        return [
            (line, words)
            for line, words in layout.words_in(area, self._lines)
            if policy in (self._policy_of_line.get(line.number) or {policy})
            and (not (in_row and tops) or abs(_top(line) - tops[0]) <= _SAME_ROW * self._scale)
        ]

    def _insurers_by_letter(self, layout: FormLayout, seen: _Matches) -> _Matches:
        """Find the company that the list has for the letter in the policy's row."""
        found: _Matches = {}
        for policy, area in form_layout.LETTER.items():
            name = FieldName(f"{policy}insurer")
            in_column = self._words_of_policy(layout, policy, area, in_row=True)
            letters = [word.text for _, words in in_column for word in words if _plain(word.text)]
            # A damaged letter can belong to a second policy.
            if seen[name] or len(letters) != 1 or (letter := letters[0].upper()) not in "ABCDEF":
                continue
            in_list = layout.words_in(insurer_name(letter), self._lines)
            found[name] = [
                Match(value, line, [run])
                for value in self._values[name][:1]
                if _plain(self.boxes.insurers.get(letter) or "") == _plain(value)
                for line, run in in_list
                if len(in_list) == 1
                and _COMPANY_NUMBER.sub("", _plain(text_of(run))) == _plain(value)
            ]
        return found

    def _marks_in_column(self, layout: FormLayout, name: FieldName) -> tuple[list[Mark], bool]:
        """Return the answers in the column, and whether the model copied just those."""
        marks: list[Mark] = []
        fits_rows = True
        for policy, area in _COLUMNS[name].items():
            in_row = [
                Mark(line, word, value, is_ours=True)
                for line, words in self._words_of_policy(layout, policy, area, in_row=False)
                for word in words
                if (value := answer_at(line, line.words.index(word))) is not None
            ]
            rows = tuple(row for row in self.boxes.rows if POLICY_FIELDS.get(row.kind) == policy)
            copied = self.boxes.model_copy(update={"rows": rows, "remarks": _NO_REMARKS}).values()
            fits_rows &= {mark.value for mark in in_row} == set(copied[name])
            marks += in_row
        return marks, fits_rows

    def _names(self) -> _Matches:
        """Find each name in its own box. The agent's company is above the insured."""
        places = {
            FieldName.INSURED_NAME: self._insured_box,
            FieldName.CERTIFICATE_HOLDER: self._holder_box,
        }
        return {
            name: [
                match
                for value in self._values[name][:1]
                for match in self._names_on_page(value, "name")
                if match.line in place
            ]
            for name, place in places.items()
        }

    def _goes_on_below(self, name: Match) -> bool:
        """Whether the next line of the box looks like more of the name, not like an address."""
        left, top = _left(name), _top(name.line)
        for line in sorted(self._lines, key=_top):
            distance = (_top(line) - top) / self._scale
            if not _SAME_LINE < distance <= _NEXT_LINE:
                continue
            same_left = [
                w for w in line.words if abs(w.box.left - left) <= _SAME_LEFT * self._scale
            ]
            if same_left:
                run = _box_from(same_left[0], line, _NEXT_BOX * self._scale)
                text = text_of(run)
                return bool(_A_WORD.search(text)) and not _ADDRESS.search(text)
        return False

    def _names_on_page(self, value: FieldValue, kind: str) -> list[Match]:
        return [
            Match(value, line, [run])
            for line in self._lines
            for run in _all_runs(line, kind)
            if _plain(text_of(run)) == _plain(value)
            and _is_whole_box(run, line, _NEXT_BOX * self._scale)
        ]

    @cached_property
    def _scale(self) -> float:
        widths = self.document.page_widths
        return widths[self.page - 1] / _USUAL_WIDTH if widths else 1

    @cached_property
    def _layout(self) -> FormLayout | None:
        return find_layout(self._lines, self._scale * _USUAL_WIDTH)

    @cached_property
    def _values(self) -> _Values:
        return self.boxes.values()

    @cached_property
    def _values_of_rows(self) -> _Values:
        return self.boxes.model_copy(update={"remarks": _NO_REMARKS}).values()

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
        """Return the policies that a date in the table can belong to, whatever the model says."""
        found: set[str] = set()
        for line in self._table:
            found |= self._policy_of_line[line.number] if _has_date(line) else set()
        return found

    def _remark(self, line: Line, seen: _Matches) -> _Remark:
        policies: Set[str] = frozenset()
        if _has_date(line):
            # Such as "umbrella policy ends 03/31/2027". Without a name, it can be any policy.
            policies = policies_named(line.text) or set(POLICIES)
        elif any(looks_like_amount(line.words, index) for index in range(len(line.words))):
            policies = policies_named(line.text)
        return _Remark(line, fields_left_out(seen, [line]) & (DATES | LIMITS), policies)

    @cached_property
    def _policy_of_line(self) -> dict[int, Set[str]]:
        """Return the policies named on or just above each line, or nothing if that is unclear."""
        found: dict[int, Set[str]] = {}
        named: Set[str] = frozenset()
        named_at = 0.0
        for line in self._table:
            # A policy number such as GL-1001 names nothing.
            text = " ".join(word.text for word in line.words if not re.search(r"\d", word.text))
            policies: Set[str] = policies_named(text)
            if _EMPLOYERS.search(text):
                policies |= {_WORKERS}
            if not policies and OTHER_POLICY.search(text):
                policies = {_OTHER}
            if policies or re.search(r"liability", text, re.I):
                named, named_at = policies, _top(line)
            # Below that, it can be the next policy, whose name is often unreadable.
            is_near = _top(line) - named_at < _BESIDE_NAME * self._scale
            found[line.number] = named if is_near else frozenset()
        return found

    @cached_property
    def _insured_box(self) -> list[Line]:
        above = self._lines[: self._lines.index(self._table[0])] if self._table else []
        labels = [line for line in above if _INSURED.fullmatch(line.words[0].text)]
        # The list of insurers starts at the same height.
        labels = labels or [line for line in above if _INSURER.search(line.text)]
        return [
            line
            for line in above
            if labels and _top(line) >= _top(labels[0]) - _NEXT_BOX * self._scale
        ]

    @cached_property
    def _holder_box(self) -> list[Line]:
        below = self._lines[self._remarks_start :]
        ends = [index for index, line in enumerate(below) if _HOLDER.search(line.text)]
        return below[ends[-1] :] if ends else below

    @cached_property
    def _remarks_start(self) -> int:
        return self._find_remarks()

    def _find_remarks(self, after: int = -1) -> int:
        """On a scan the label can be unreadable, so this is less strict than a FormPage."""
        lowest = max(map(_top, self._lines), default=0)
        labels = [
            i for i, line in enumerate(self._lines) if i > after and _REMARKS.search(line.text)
        ]
        low = [i for i, line in enumerate(self._lines) if _top(line) > _USUAL_REMARKS * lowest]
        return (labels or low or [len(self._lines)])[0]

    @cached_property
    def _headings(self) -> int:
        """Return the line with the headings of the table, or -1."""
        return next((i for i, line in enumerate(self._lines) if _TABLE.search(line.text)), -1)

    @cached_property
    def _lines_below_table(self) -> list[Line]:
        """Everything from the remarks on, also if their unreadable label is higher than usual."""
        # A company's name can have the words of the label, such as "Vehicles".
        return self._below_table_box or self._lines[self._find_remarks(self._headings) :]

    @cached_property
    def _below_table_box(self) -> list[Line]:
        """Everything from the remarks on by the form's layout, or nothing if that is unknown."""
        in_box = self._layout.words_in(form_layout.BELOW_TABLE, self._lines) if self._layout else []
        first = min((self._lines.index(line) for line, _ in in_box), default=len(self._lines))
        return self._lines[first:]

    @cached_property
    def _outside_table(self) -> Set[int]:
        """Return the lines that a person may set aside, because they are no rows of the table.

        A guess where the remarks start is not enough for that.
        """
        labels = [
            index
            for index, line in enumerate(self._lines)
            if index > self._headings and _WHOLE_LABEL.search(line.text)
        ]
        below = self._below_table_box or (self._lines[labels[0] :] if labels else [])
        others = [line for line in self.document.lines if line.page != self.page]
        return {line.number for line in below + others}

    @cached_property
    def _table(self) -> list[Line]:
        """The rows of the policies, between their headings and the remarks."""
        above = self._lines[: self._remarks_start]
        headings = [index for index, line in enumerate(above) if _TABLE.search(line.text)]
        return above[headings[0] + 1 if headings else 1 :]

    @cached_property
    def _free_text(self) -> list[Line]:
        """The remarks and all other pages, where a policy can be contradicted."""
        below = self._lines[self._remarks_start :]
        ends = [index for index, line in enumerate(below) if _HOLDER.search(line.text)]
        remarks = below[: ends[-1]] if ends else below
        return remarks + [line for line in self.document.lines if line.page != self.page]


def _open_remarks(
    remarks: Sequence[_Remark],
    fields: Mapping[FieldName, ExtractedField],
    settled: Mapping[FieldName, ExtractedField],
) -> Remarks | None:
    """Return the remarks that are the only doubt about some fields, for one question (ADR 32)."""
    waiting = {name for name in FieldName if settled[name].status != fields[name].status}
    values = {name for name in waiting if settled[name].status is FieldStatus.FOUND}
    places = tuple(
        whole_line(remark.line)
        for remark in remarks
        if remark.fields & values
        or any(name.startswith(tuple(remark.policies)) for name in waiting - values)
    )
    return Remarks(places, frozenset(waiting)) if 0 < len(places) <= _MOST_REMARKS else None


def _numbers(words: Sequence[Word]) -> list[Word]:
    # Three zeros can be recognized as letters.
    return [word for word in words if re.search(r"\d|[oOQ]{3}", word.text)]


def _match_of(mark: Mark) -> Match:
    return Match(mark.value, mark.line, [(mark.word,)])


def _has_date(line: Line) -> bool:
    return any(looks_like_date(line.words, index) for index in range(len(line.words)))


def _all_runs(line: Line, kind: str) -> list[_Run]:
    return [run for size in range(1, _MOST_WORDS[kind] + 1) for run in runs(line, size)]


def _is_whole_box(run: _Run, line: Line, next_box: float) -> bool:
    """Whether no word of the same box is before or after the run."""
    return not _beside(run, line, next_box)


def _beside(run: _Run, line: Line, next_box: float) -> list[Word]:
    """Return the words of the same box before and after the run."""
    first = next(
        index for index in range(len(line.words)) if line.words[index : index + len(run)] == run
    )
    found: list[Word] = []
    left, right = run[0].box.left, run[-1].box.right
    for word in reversed(line.words[:first]):
        if left - word.box.right > next_box or word.text.rstrip().endswith((":", ";")):
            break
        found.append(word)
        left = word.box.left
    for word in line.words[first + len(run) :]:
        if word.box.left - right > next_box:
            break
        found.append(word)
        right = word.box.right
    return found


def _box_from(first: Word, line: Line, next_box: float) -> _Run:
    """Return the word with the words of the same box after it."""
    after = [w for w in _beside((first,), line, next_box) if w.box.left > first.box.left]
    return (first, *after)


def _likeness(wanted: str, text: str) -> float:
    return SequenceMatcher(None, _strokes(wanted), _strokes(text)).ratio()


def _fits_date(value: FieldValue, text: str) -> bool:
    if not isinstance(value, date):
        return False
    if (stated := parse_value(_ANY_DATE, text)) is not None:
        return stated == value
    text = re.sub(r"(?<=\d)-(?=\d)", "/", text)
    # 1/11 and 11/1 have the same strokes, so they fit neither.
    return _dates_by_strokes(value.year).get(_strokes(text)) == {value}


@cache
def _dates_by_strokes(year: int) -> dict[str, set[date]]:
    dates: dict[str, set[date]] = {}
    for number in range(date(year, 1, 1).toordinal(), date(year, 12, 31).toordinal() + 1):
        day = date.fromordinal(number)
        for month_text in {str(day.month), f"{day.month:02}"}:
            for day_text in {str(day.day), f"{day.day:02}"}:
                for year_text in (str(year), f"{year % 100:02}"):
                    written = _strokes(f"{month_text}/{day_text}/{year_text}")
                    dates.setdefault(written, set()).add(day)
    return dates


def _fits_amount(value: FieldValue, text: str) -> bool:
    amount = _PRINTED_AMOUNT.fullmatch(re.sub(r"[oOQ]", "0", text))
    return amount is not None and re.sub(r"[ ,.]", "", amount[1]) == str(value)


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
