"""Accepts what the LLM claims only as far as the document's own words confirm it."""

import re
from collections.abc import Mapping, Sequence, Set
from dataclasses import dataclass

from coverlane.application.policies import POLICIES, policies_named
from coverlane.application.standard_form import FormPage, Mark, split_pages
from coverlane.domain.certificate import (
    YES_OR_NO,
    Evidence,
    ExtractedField,
    FieldName,
    FieldStatus,
    FieldValue,
    parse_value,
)
from coverlane.domain.document import Box, Document, Line, Word

DATES = frozenset(name for name in FieldName if name.endswith("_date"))
LIMITS = frozenset(name for name in FieldName if name.endswith("_limit"))
_POLICY_NUMBERS = frozenset(name for name in FieldName if name.endswith("_policy_number"))
LABELS = {
    FieldName.ADDITIONAL_INSURED: re.compile(
        r"\b(?:additional|addl|add'l)[ .-]+(?:insureds?|insd)\b", re.I
    ),
    FieldName.WAIVER_OF_SUBROGATION: re.compile(r"\b(?:waiver of )?subr(?:ogation)?\b", re.I),
}
# On the standard form, one of these is next to each limit.
_LIMIT_LABELS = {
    FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT: re.compile(r"occurren", re.I),
    FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT: re.compile(r"general agg|gen'?l agg", re.I),
    FieldName.AUTO_LIABILITY_LIMIT: re.compile(r"single|combined", re.I),
    FieldName.UMBRELLA_LIMIT: re.compile(r"occurren|aggreg", re.I),
}
# "Rented premises (each occurrence)" also has one of those labels.
_OTHER_LIMITS = re.compile(
    r"\b(?:rented|premises|med exp|personal|products|bodily|property|disease|each accident)\b", re.I
)
_COMPANIES = frozenset(
    name
    for name in FieldName
    if name.endswith("_insurer") or name in (FieldName.INSURED_NAME, FieldName.CERTIFICATE_HOLDER)
)
# Recognized text has O for 0 and "Comnanv" for "Company", or moves a name to another line, and
# nothing else on the page shows the mistake.
_MISREAD_ON_SCANS = _POLICY_NUMBERS | (_COMPANIES - {FieldName.INSURED_NAME})
# Words that can mean policies the line does not name. "Excess" can also mean the umbrella.
_OTHER_POLICIES = re.compile(
    r"\bexcess\b|\b(?:all|any|both|each|every|other)\b(?: \w+)? (?:polic(?:y|ies)|coverages?)\b",
    re.I,
)

_PUNCTUATION = "$.,;:()?"
# These look for a date or an amount anywhere in a word, because several can be joined, as in
# 07/01/2026-06/30/2027 or 500,000/1,000,000.
_NUMERIC_DATE = re.compile(r"(?<!\d)\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}(?!\d)")
_MONTH = re.compile(
    r"(?<![a-z])(?:jan(uary)?|feb(ruary)?|mar(ch)?|apr(il)?|may|june?|july?|aug(ust)?"
    r"|sept?(ember)?|oct(ober)?|nov(ember)?|dec(ember)?)(?![a-z])",
    re.I,
)
_AMOUNT = re.compile(
    r"(?<!\d)\d{1,3}(?:,\d{3})+(?!\d)|(?<!\d)\d{2,}000(?!\d)|(?<![\w.])\d+(?:\.\d+)?(?:k|m|mm)\b",
    re.I,
)
_CURRENCY = re.compile(r"\$|USD", re.I)
_LARGE_NUMBER_WORDS = ("thousand", "million")
# The smallest one on 60 real certificates was 300,000, so this is the start of a larger one.
_SMALLEST_LIMIT = 10_000
# A date such as "Jun 30, 2027" has the most words.
_MAX_VALUE_WORDS = 3


@dataclass(frozen=True)
class Claim:
    """One place that states a field, according to the LLM."""

    value: str
    quote: str
    line: int


@dataclass(frozen=True)
class Match:
    value: FieldValue
    line: Line
    # Every copy of the value on the line, because any of them could be meant.
    copies: list[tuple[Word, ...]]


def check_claims(
    claims: Mapping[FieldName, Sequence[Claim]], document: Document
) -> dict[FieldName, ExtractedField]:
    """Accept a value only if all claims about it are confirmed and agree, and none was left out.

    The LLM sometimes ignores a remark that contradicts a policy. So a date, an amount or a yes/no
    label that no claim explains makes the fields it could belong to unclear.

    The standard form always prints some of those, so there only its remarks count (ADR 24).
    """
    forms, others = split_pages(document)
    marks = {name: [mark for form in forms for mark in form.marks()[name]] for name in LABELS}
    matches = {
        name: [
            _confirm_mark(claim, marks.get(name, [])) or _confirm(name, claim, document)
            for claim in claims.get(name, [])
        ]
        for name in FieldName
    }
    confirmed = {name: [match for match in found if match] for name, found in matches.items()}
    searched = [line for form in forms for line in form.remarks] + others
    doubtful = fields_left_out(confirmed, searched)
    if forms:
        doubtful |= _incomplete_policies(matches)
    # Policies can have different answers, and the LLM can leave some out.
    doubtful |= {
        name
        for name, found in marks.items()
        if found and ({mark.value for mark in found} != {m.value for m in confirmed[name]})
    }
    for form in forms:
        doubtful |= _from_the_wrong_place(confirmed, form)
        doubtful |= _rows_with_unexplained_dates(confirmed, form)
        doubtful |= _insurers_with_another_letter(confirmed, form)
    if document.scanned:
        doubtful |= {name for name in _MISREAD_ON_SCANS if confirmed[name]}
        doubtful |= limits_cut_off(confirmed)

    fields: dict[FieldName, ExtractedField] = {}
    for name, found in confirmed.items():
        agree = all(_same(match.value, found[0].value) for match in found)
        if name in doubtful or len(found) < len(matches[name]) or not agree:
            fields[name] = ExtractedField(FieldStatus.UNCLEAR)
        elif not found:
            fields[name] = ExtractedField(FieldStatus.MISSING)
        else:
            fields[name] = accept(found[0])
    return fields


def _incomplete_policies(matches: Mapping[FieldName, Sequence[object]]) -> set[FieldName]:
    """Return what the LLM did not find of each policy that it did find, and names it left out.

    On the standard form, every policy has an insurer, a number and dates, so the LLM may have
    forgotten them. An insurer alone is not a policy.
    """
    doubtful = {
        name for name in (FieldName.INSURED_NAME, FieldName.CERTIFICATE_HOLDER) if not matches[name]
    }
    for policy in POLICIES:
        names = {name for name in FieldName if name.startswith(policy)}
        stated = {name for name in names if matches[name]}
        if stated:
            doubtful |= names - stated
        if all(name.endswith("_insurer") for name in stated):
            doubtful |= stated
    return doubtful


def accept(match: Match) -> ExtractedField:
    box = _around([word for copy in match.copies for word in copy])
    evidence = Evidence(match.line.page, box, text_of(match.copies[0]))
    return ExtractedField(FieldStatus.FOUND, match.value, evidence)


def whole_line(line: Line) -> Evidence:
    return Evidence(line.page, _around(list(line.words)), line.text)


def _confirm_mark(claim: Claim, marks: Sequence[Mark]) -> Match | None:
    """Confirm an answer that is only an X, a Y or an N in a column of the standard form."""
    for mark in marks:
        if (
            mark.is_ours
            and mark.line.number == claim.line
            and _comparable(claim.quote) == _comparable(mark.word.text)
            and claim.value.strip().casefold() == ("yes" if mark.value else "no")
        ):
            return Match(mark.value, mark.line, [(mark.word,)])
    return None


def _confirm(name: FieldName, claim: Claim, document: Document) -> Match | None:
    line = next((line for line in document.lines if line.number == claim.line), None)
    claimed = parse_value(name, claim.value)
    if not line or claimed is None:
        return None

    copies = _find(claim.quote, line)
    if name in LABELS:
        # "Yes" alone could answer another question on the same line.
        copies = [copy for copy in copies if _find_answers(name, copy)]
        copies = copies or _find_answers(name, line.words)
    elif not copies and name in DATES | LIMITS:
        # The LLM often rewrites May 9, 2027 as 2027-05-09. The value must still be on the line.
        copies = _find_value(name, claimed, line)

    # The value comes from the document's own words, not from the LLM's copy of them.
    values = [parse_value(name, text_of(copy)) for copy in copies]
    if not values or any(value is None or not _same(value, claimed) for value in values):
        return None
    return Match(claimed if values[0] is None else values[0], line, copies)


def _find(quote: str, line: Line) -> list[tuple[Word, ...]]:
    """Find the quote in the line as whole words, so 1,000,000 does not match 11,000,000."""
    wanted = _comparable(quote)
    if not wanted:
        return []
    return [words for words in runs(line, len(wanted)) if _comparable(text_of(words)) == wanted]


def _find_value(name: FieldName, value: FieldValue, line: Line) -> list[tuple[Word, ...]]:
    for size in range(1, _MAX_VALUE_WORDS + 1):
        if copies := [
            words for words in runs(line, size) if parse_value(name, text_of(words)) == value
        ]:
            return copies
    return []


def _find_answers(name: FieldName, words: tuple[Word, ...]) -> list[tuple[Word, ...]]:
    """Find each label of a yes/no field, up to the first answer after it."""
    text = text_of(words)
    others = [label for other, label in LABELS.items() if other != name]
    found: list[tuple[Word, ...]] = []
    for label in LABELS[name].finditer(text):
        answer = YES_OR_NO.search(text, label.end())
        # An answer after another label belongs to that one.
        if answer and not any(other.search(text, label.end(), answer.start()) for other in others):
            first = text.count(" ", 0, label.start())
            last = text.count(" ", 0, answer.start())
            found.append(words[first : last + 1])
    return found


def fields_left_out(
    confirmed: Mapping[FieldName, Sequence[Match]], lines: Sequence[Line]
) -> set[FieldName]:
    # Only a field of the same kind explains a date or an amount. A long name could hide one.
    policy_numbers = _policy_number_words(confirmed)
    dates = _words_of(confirmed, DATES) | policy_numbers
    amounts = _words_of(confirmed, LIMITS) | policy_numbers

    left_out: set[FieldName] = set()
    for line in lines:
        for index, word in enumerate(line.words):
            if (line.number, word) not in dates and looks_like_date(line.words, index):
                left_out |= _could_belong_to(line, DATES, confirmed)
            if (line.number, word) not in amounts and looks_like_amount(line.words, index):
                left_out |= _could_belong_to(line, LIMITS, confirmed)
        for name, label in LABELS.items():
            explained = _words_of(confirmed, {name})
            for mention in label.finditer(line.text):
                last_word = line.words[line.text.count(" ", 0, mention.end())]
                if (line.number, last_word) not in explained:
                    left_out.add(name)
    return left_out


def _from_the_wrong_place(
    confirmed: Mapping[FieldName, Sequence[Match]], form: FormPage
) -> set[FieldName]:
    """Find values from the row of another policy, or from the row of a limit we do not check."""
    page = form.policies[0].page if form.policies else None
    rows = {line.number: policies for line, policies in form.rows()}
    remarks = {line.number for line in form.remarks}

    wrong: set[FieldName] = set()
    for name in DATES | LIMITS | _POLICY_NUMBERS:
        for match in confirmed[name]:
            number = match.line.number
            if match.line.page != page or number in remarks:
                continue
            # Empty if the name of the policy could not be read.
            policies = rows.get(number)
            own_row = policies is not None and (not policies or name.startswith(tuple(policies)))
            if not own_row or (name in LIMITS and not _has_label(name, match.line, form)):
                wrong.add(name)
    return wrong


def _insurers_with_another_letter(
    confirmed: Mapping[FieldName, Sequence[Match]], form: FormPage
) -> set[FieldName]:
    """Find insurers whose letter in the list is not the one beside the policy."""
    wrong: set[FieldName] = set()
    for policy in POLICIES:
        insurer = FieldName(f"{policy}insurer")
        rows = [
            match.line
            for name in DATES | _POLICY_NUMBERS
            if name.startswith(policy)
            for match in confirmed[name]
        ]
        expected = form.letters_of_policy(policy, rows)
        given = {letter for m in confirmed[insurer] if (letter := form.letter_of_company(m.line))}
        if expected and given and expected != given:
            wrong.add(insurer)
    return wrong


def _has_label(name: FieldName, line: Line, form: FormPage) -> bool:
    label = _LIMIT_LABELS[name]
    if _OTHER_LIMITS.search(line.text):
        return False
    # An amount is often a little above or below its label.
    return any(
        label.search(near.text) and not _OTHER_LIMITS.search(near.text)
        for near in form.policies
        if abs(near.number - line.number) <= 1
    )


def _rows_with_unexplained_dates(
    confirmed: Mapping[FieldName, Sequence[Match]], form: FormPage
) -> set[FieldName]:
    """Return the dates and the empty fields of each policy with a date that nothing explains.

    The LLM skipped the policy, or took a date from the wrong column.
    """
    dates = _words_of(confirmed, DATES) | _policy_number_words(confirmed)
    doubtful: set[FieldName] = set()
    for line, policies in form.rows():
        if any(
            (line.number, word) not in dates and looks_like_date(line.words, index)
            for index, word in enumerate(line.words)
        ):
            doubtful |= {
                name
                for name in FieldName
                if name.startswith(tuple(policies or ())) and (name in DATES or not confirmed[name])
            }
    return doubtful


def _could_belong_to(
    line: Line, kind: Set[FieldName], confirmed: Mapping[FieldName, Sequence[Match]]
) -> set[FieldName]:
    """Return the fields of the policies the line names, or of all policies if it names none.

    A field without a value is always included, because the LLM may have skipped its policy.
    """
    text = line.text
    for company in {str(match.value) for name in _COMPANIES for match in confirmed[name]}:
        # A company called "Harbor Auto Glass" does not name an auto policy.
        text = re.sub(re.escape(company), " ", text, flags=re.I)
    named = tuple(policies_named(text))
    if not named or _OTHER_POLICIES.search(text):
        return set(kind)
    return {name for name in kind if name.startswith(named) or not confirmed[name]}


def _words_of(
    confirmed: Mapping[FieldName, Sequence[Match]], names: Set[FieldName]
) -> set[tuple[int, Word]]:
    return {
        (match.line.number, word)
        for name in names
        for match in confirmed[name]
        for copy in match.copies
        for word in copy
    }


def limits_cut_off(seen: Mapping[FieldName, Sequence[Match]]) -> set[FieldName]:
    """Find limits that can go on, such as "500," if a scanner missed the edge of the page."""
    return {
        name
        for name in LIMITS
        for match in seen[name]
        if (isinstance(match.value, int) and match.value < _SMALLEST_LIMIT)
        or any(_ends_in_comma(copy, match.line) for copy in match.copies)
    }


def _ends_in_comma(copy: tuple[Word, ...], line: Line) -> bool:
    """Whether a comma, maybe with dirt after it, is the last thing on the line."""
    rest = line.words[line.words.index(copy[-1]) :]
    _, comma, after = text_of(rest).rpartition(",")
    return bool(comma) and not re.search(r"[^\W_]", after)


def _policy_number_words(
    confirmed: Mapping[FieldName, Sequence[Match]],
) -> set[tuple[int, Word]]:
    """Policy numbers such as GL-12-34-5678 look like dates. A real date does not count."""
    return {
        (match.line.number, copy[0])
        for name in _POLICY_NUMBERS
        for match in confirmed[name]
        for copy in match.copies
        if len(copy) == 1
        and parse_value(FieldName.UMBRELLA_EXPIRY_DATE, copy[0].text) is None
        and parse_value(FieldName.UMBRELLA_LIMIT, copy[0].text) is None
    }


def looks_like_date(words: tuple[Word, ...], index: int) -> bool:
    text = words[index].text
    if _NUMERIC_DATE.search(text):
        return True
    nearby = text_of(words[max(index - 1, 0) : index + 2])
    return bool(_MONTH.search(text)) and any(character.isdigit() for character in nearby)


def looks_like_amount(words: tuple[Word, ...], index: int) -> bool:
    text = words[index].text
    if _AMOUNT.search(text):
        return True
    before = words[index - 1].text if index else ""
    after = _comparable(words[index + 1].text)[0] if index + 1 < len(words) else ""
    has_currency = bool(_CURRENCY.search(text) or _CURRENCY.fullmatch(before))
    has_digit = any(character.isdigit() for character in text)
    return has_digit and (has_currency or after in _LARGE_NUMBER_WORDS)


def runs(line: Line, size: int) -> list[tuple[Word, ...]]:
    return [line.words[start : start + size] for start in range(len(line.words) - size + 1)]


def _same(one: FieldValue, other: FieldValue) -> bool:
    return _comparable(str(one)) == _comparable(str(other))


def text_of(words: tuple[Word, ...]) -> str:
    return " ".join(word.text for word in words)


def _comparable(text: str) -> list[str]:
    return [word.strip(_PUNCTUATION).casefold() for word in text.split()]


def _around(words: list[Word]) -> Box:
    return Box(
        min(word.box.left for word in words),
        min(word.box.top for word in words),
        max(word.box.right for word in words),
        max(word.box.bottom for word in words),
    )
