"""Finds the parts of the industry's standard certificate form (ADR 24).

The form always prints dates, limits and labels that belong to none of our fields, such as its issue
date. Only its remarks box is free text, where a policy can be contradicted.
"""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from itertools import groupby

from coverlane.application.policies import policies_named
from coverlane.domain.document import Document, Line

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
_OTHER_POLICY = re.compile(
    r"(?<!employers )(?<!employers['’] )(?<!employer['’]s )\bliability\b|\bpollution\b",  # noqa: RUF001
    re.I,
)


@dataclass(frozen=True)
class FormPage:
    policies: tuple[Line, ...]
    remarks: tuple[Line, ...]

    def rows(self) -> Iterator[tuple[Line, frozenset[str]]]:
        """Return each line of the policies with the start of the field names of its policy.

        A policy's name is on the first of its lines.
        """
        named: frozenset[str] = frozenset()
        for line in self.policies:
            if starting := policies_named(line.text):
                named = starting
            elif _OTHER_POLICY.search(line.text):
                named = frozenset()
            yield line, named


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
    return FormPage(lines[policies + 1 : remarks], lines[remarks:end])


def _first(heading: re.Pattern[str], lines: tuple[Line, ...], start: int) -> int | None:
    return next(
        (index for index in range(start, len(lines)) if heading.search(lines[index].text)), None
    )
