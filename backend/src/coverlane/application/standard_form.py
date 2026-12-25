"""Finds the parts of the industry's standard certificate form (ADR 24).

The form always prints dates, limits and labels that belong to none of our fields, such as its issue
date. Only its remarks box is free text, where a policy can be contradicted.
"""

import re
from collections.abc import Collection, Iterator, Mapping
from dataclasses import dataclass
from itertools import groupby

from coverlane.application.policies import policies_named
from coverlane.domain.certificate import FieldName
from coverlane.domain.document import Document, Line, Word

# Two headings must match, because the strict check stops for what they enclose. Recognized text
# often spoils one of a heading's words.
_POLICIES_HEADING = re.compile(r"\btype of insurance\b|\bpolicy number\b.*\blimits\b", re.I)
_REMARKS_HEADING = re.compile(
    r"\bdescription of op\w*\s*/|\boperations\s*/\s*loc|/\s*vehicles\b", re.I
)
# Nothing else may be on the line, because remarks can start with the same words.
_NEXT_HEADING = re.compile(r"\W*certificate holder\W*(?:cancellation\W*)?", re.I)
# The form has empty rows for policies we do not check, such as professional liability. Employers'
# liability is a part of workers' compensation.
OTHER_POLICY = re.compile(r"\b(?:professional|pollution|employment practices|cyber|liquor)\b", re.I)
# Either another policy or one of ours with a misread name.
_UNKNOWN_POLICY = re.compile(
    r"(?<!employers )(?<!employers['’] )(?<!employer['’]s )\bliability\b",  # noqa: RUF001
    re.I,
)
# The headings are often "ADDL SUBR" on one line and "INSD WVD" on the next.
_COLUMNS = {
    FieldName.ADDITIONAL_INSURED: re.compile(r"\W*(?:add'?l|insd)\W*", re.I),
    FieldName.WAIVER_OF_SUBROGATION: re.compile(r"\W*(?:subr|wvd)\W*", re.I),
}
_INSURER_LETTER = re.compile(r"\binsurer ([A-F])\b", re.I)
_MARKS = {"x": True, "y": True, "yes": True, "n": False, "no": False}
# In points. The two columns are about 20 apart.
_MAX_DISTANCE = 10


@dataclass(frozen=True)
class Mark:
    """An answer in one of the two yes/no columns."""

    line: Line
    word: Word
    value: bool
    # False if the name of the policy could not be read, so it may be one we do not check.
    is_ours: bool


@dataclass(frozen=True)
class FormPage:
    above: tuple[Line, ...]
    headings: tuple[Line, ...]
    policies: tuple[Line, ...]
    remarks: tuple[Line, ...]

    def rows(self) -> Iterator[tuple[Line, frozenset[str] | None]]:
        """Return each line of the policies with the start of the field names of its policy.

        A policy's name is on the first of its lines. The result is None for a policy we do not
        check, and empty before the first name that could be read.
        """
        named: frozenset[str] | None = frozenset()
        for line in self.policies:
            if starting := policies_named(line.text):
                named = starting
            elif OTHER_POLICY.search(line.text) or _UNKNOWN_POLICY.search(line.text):
                named = None
            yield line, named

    def letter_of_company(self, company: Line) -> str | None:
        """Return the letter that the list above the policies gives to the company on this line."""
        if company not in self.above:
            return None
        letters = [
            (abs(line.words[0].box.top - company.words[0].box.top), found[1].upper())
            for line in self.above
            if (found := _INSURER_LETTER.search(line.text))
        ]
        return min(letters)[1] if letters else None

    def letters_of_policy(self, policy: str, lines: Collection[Line]) -> set[str]:
        """Return the letters at the start of the policy's lines, which stand for its insurers.

        The given lines state its number or dates. They belong to it even if its name is misread.
        """
        return {
            first
            for line, policies in self.rows()
            if (line in lines or policy in (policies or ()))
            and re.fullmatch("[A-F]", first := line.words[0].text.upper())
        }

    def columns(self) -> Mapping[FieldName, float]:
        """Return the middle of each yes/no column whose heading can be read."""
        return {
            name: _middle(words)
            for name, heading in _COLUMNS.items()
            if (
                words := [
                    word
                    for line in self.headings
                    for word in line.words
                    if heading.fullmatch(word.text)
                ]
            )
        }

    def marks(self) -> Mapping[FieldName, list[Mark]]:
        """Return the answers in each yes/no column, except those of policies we do not check."""
        columns = self.columns()
        marks: dict[FieldName, list[Mark]] = {name: [] for name in _COLUMNS}
        is_other = False
        for line, policies in self.rows():
            if policies or _UNKNOWN_POLICY.search(line.text):
                is_other = False
            if not policies and OTHER_POLICY.search(line.text):
                is_other = True
            for index, word in enumerate(line.words):
                value = answer_at(line, index)
                if value is None or is_other or not columns:
                    continue
                distances = {
                    name: abs(_middle([word]) - middle) for name, middle in columns.items()
                }
                nearest = min(distances, key=distances.__getitem__)
                if distances[nearest] <= _MAX_DISTANCE:
                    marks[nearest].append(Mark(line, word, value, bool(policies)))
        return marks


def answer_at(line: Line, index: int) -> bool | None:
    """Return the answer that a word is, if it stands in one of the two yes/no columns."""
    # "N / A" and "Y / N" are printed in and near these columns.
    beside = {other.text for other in line.words[max(index - 1, 0) : index + 2]}
    return None if "/" in beside else _MARKS.get(line.words[index].text.strip(".,").casefold())


def split_pages(document: Document) -> tuple[list[FormPage], list[Line]]:
    """Return the pages that are the standard form, and every line of the other pages."""
    forms: list[FormPage] = []
    others: list[Line] = []
    for _, group in groupby(document.lines, key=lambda line: line.page):
        lines = tuple(group)
        if form := _read_form(lines):
            forms.append(form)
        else:
            others.extend(lines)
    return forms, others


def _read_form(lines: tuple[Line, ...]) -> FormPage | None:
    policies = _first(_POLICIES_HEADING, lines, 0)
    if policies is None:
        return None
    remarks = _first(_REMARKS_HEADING, lines, policies + 1)
    if remarks is None:
        return None
    # The last one, because a line of the remarks can look the same.
    end = max(
        (
            index
            for index in range(remarks + 1, len(lines))
            if _NEXT_HEADING.fullmatch(lines[index].text)
        ),
        default=len(lines),
    )
    headings = lines[max(policies - 1, 0) : policies + 2]
    return FormPage(lines[:policies], headings, lines[policies + 1 : remarks], lines[remarks:end])


def _middle(words: list[Word]) -> float:
    return sum(word.box.left + word.box.right for word in words) / (2 * len(words))


def _first(heading: re.Pattern[str], lines: tuple[Line, ...], start: int) -> int | None:
    return next(
        (index for index in range(start, len(lines)) if heading.search(lines[index].text)), None
    )
