"""The fields of an insurance certificate, and how to read their values from its text."""

import re
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from coverlane.domain.document import Box

type FieldValue = str | int | bool | date


class FieldName(StrEnum):
    INSURED_NAME = "insured_name"
    CERTIFICATE_HOLDER = "certificate_holder"
    GENERAL_LIABILITY_INSURER = "general_liability_insurer"
    GENERAL_LIABILITY_POLICY_NUMBER = "general_liability_policy_number"
    GENERAL_LIABILITY_EFFECTIVE_DATE = "general_liability_effective_date"
    GENERAL_LIABILITY_EXPIRY_DATE = "general_liability_expiry_date"
    GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT = "general_liability_each_occurrence_limit"
    GENERAL_LIABILITY_AGGREGATE_LIMIT = "general_liability_aggregate_limit"
    AUTO_LIABILITY_INSURER = "auto_liability_insurer"
    AUTO_LIABILITY_POLICY_NUMBER = "auto_liability_policy_number"
    AUTO_LIABILITY_EFFECTIVE_DATE = "auto_liability_effective_date"
    AUTO_LIABILITY_EXPIRY_DATE = "auto_liability_expiry_date"
    AUTO_LIABILITY_LIMIT = "auto_liability_limit"
    WORKERS_COMPENSATION_INSURER = "workers_compensation_insurer"
    WORKERS_COMPENSATION_POLICY_NUMBER = "workers_compensation_policy_number"
    WORKERS_COMPENSATION_EFFECTIVE_DATE = "workers_compensation_effective_date"
    WORKERS_COMPENSATION_EXPIRY_DATE = "workers_compensation_expiry_date"
    UMBRELLA_INSURER = "umbrella_insurer"
    UMBRELLA_POLICY_NUMBER = "umbrella_policy_number"
    UMBRELLA_EFFECTIVE_DATE = "umbrella_effective_date"
    UMBRELLA_EXPIRY_DATE = "umbrella_expiry_date"
    UMBRELLA_LIMIT = "umbrella_limit"
    ADDITIONAL_INSURED = "additional_insured"
    WAIVER_OF_SUBROGATION = "waiver_of_subrogation"


# US order only: 01/02/2027 is January 2.
_DATE_FORMATS = ("%m/%d/%Y", "%m-%d-%Y", "%Y-%m-%d", "%b %d, %Y", "%B %d, %Y")
_DOLLARS = re.compile(r"(?:USD\s*|\$\s*)?(\d{1,3}(?:,\d{3})+|\d+)")
# Can follow a value in a sentence or a label.
_PUNCTUATION = " .,;:()"
# A whole word of its own, so N/A and Y/N are not answers.
YES_OR_NO = re.compile(r"(?<![\w/])(?:yes|no|y|n)(?![\w/-])", re.IGNORECASE)
_ANSWERS = {"yes": True, "y": True, "no": False, "n": False}

_MAX_TYPED_CHARACTERS = 200
_CONTROL_CHARACTER = re.compile(r"[\x00-\x1f\x7f]")
_MIN_YEAR = 1900
_MAX_DOLLARS = 999_999_999_999


def _value_type(field: FieldName) -> type:
    if field.endswith("_date"):
        return date
    if field.endswith("_limit"):
        return int
    if field in (FieldName.ADDITIONAL_INSURED, FieldName.WAIVER_OF_SUBROGATION):
        return bool
    return str


def has_valid_type(field: FieldName, value: FieldValue) -> bool:
    # An exact match, because True is also an int.
    if type(value) is not _value_type(field):
        return False
    if isinstance(value, str):
        # Postgres cannot store a NUL character.
        return bool(value.strip()) and "\0" not in value
    return not isinstance(value, int) or value >= 0


def value_to_text(value: FieldValue) -> str:
    """Write a value for storage: dates as YYYY-MM-DD, answers as yes or no."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def value_from_text(field: FieldName, text: str) -> FieldValue:
    """Read back what value_to_text wrote."""
    kind = _value_type(field)
    if kind is date:
        return date.fromisoformat(text)
    if kind is bool:
        return text == "yes"
    return int(text) if kind is int else text


def read_typed_value(field: FieldName, text: str) -> FieldValue | None:
    """Read a value that a person typed, or return None if it is not written as value_to_text does.

    The limits only catch typing mistakes.
    """
    if len(text) > _MAX_TYPED_CHARACTERS or _CONTROL_CHARACTER.search(text):
        return None
    try:
        value = value_from_text(field, text)
    except ValueError:
        return None
    if value_to_text(value) != text or not has_valid_type(field, value):
        return None
    if isinstance(value, date) and value.year < _MIN_YEAR:
        return None
    # An answer is also an int.
    if isinstance(value, int) and value > _MAX_DOLLARS:
        return None
    return value


def parse_value(field: FieldName, text: str) -> FieldValue | None:
    """Read the field's value from its text, or return None if it is not completely clear."""
    text = " ".join(text.split())
    kind = _value_type(field)
    if kind is date:
        return _parse_date(text.strip(_PUNCTUATION))
    if kind is int:
        return _parse_dollars(text.strip(_PUNCTUATION))
    if kind is bool:
        return _parse_yes_or_no(text)
    return text or None


def _parse_date(text: str) -> date | None:
    for date_format in _DATE_FORMATS:
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue
    return None


def _parse_dollars(text: str) -> int | None:
    match = _DOLLARS.fullmatch(text)
    return int(match[1].replace(",", "")) if match else None


def _parse_yes_or_no(text: str) -> bool | None:
    answers = [_ANSWERS[word.lower()] for word in YES_OR_NO.findall(text)]
    return answers[0] if len(answers) == 1 else None


class FieldStatus(StrEnum):
    FOUND = "found"
    # It has a value, but nothing else on the certificate confirms it. A person must compare it.
    UNCONFIRMED = "unconfirmed"
    MISSING = "missing"
    UNCLEAR = "unclear"


@dataclass(frozen=True)
class Evidence:
    """Where the document states a value."""

    page: int
    box: Box
    quote: str


@dataclass(frozen=True)
class ExtractedField:
    """A found value has evidence, an unconfirmed one sometimes. Other fields have neither."""

    status: FieldStatus
    value: FieldValue | None = None
    evidence: Evidence | None = None


@dataclass(frozen=True)
class Remarks:
    """Text outside the table of policies, with a date or an amount that nothing explains."""

    places: tuple[Evidence, ...]
    # Fields that wait only for a person to say that this text is about something else. Then an
    # unconfirmed value counts as found, and an unclear field as missing.
    fields: frozenset[FieldName]


@dataclass(frozen=True)
class Reading:
    """What was read from a certificate. Its fields are as if the remarks changed them."""

    fields: dict[FieldName, ExtractedField]
    remarks: Remarks | None = None
    # Its picture would have helped, but could not be used. So more is unclear or missed.
    without_picture: bool = False
