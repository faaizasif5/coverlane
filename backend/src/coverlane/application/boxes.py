"""What the model copied from the picture of a certificate, box by box (ADR 27)."""

import re
from collections.abc import Iterator, Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict

from coverlane.domain.certificate import (
    FieldName,
    FieldValue,
    parse_value,
    read_typed_value,
    value_to_text,
)

type Policy = Literal["general", "auto", "umbrella", "workers", "other"]

# The start of the field names of each policy that we check.
POLICY_FIELDS: Mapping[str, str] = {
    "general": "general_liability_",
    "auto": "auto_liability_",
    "umbrella": "umbrella_",
    "workers": "workers_compensation_",
}
# One amount, maybe with cents. Words after it are fine, but not a unit or a second amount.
_AMOUNT = re.compile(
    r"\D*(\d{1,3}(?:,\d{3})+|\d+)(?:\.\d\d)?(?! ?(?:k|m|mm|mil\w*|thou\w*)\b)\D*", re.I
)
_NOT_APPLICABLE = re.compile(r"\s*n\s*/?\s*a\s*", re.I)
_ANSWERS = {"Y": "yes", "X": "yes", "YES": "yes", "N": "no", "NO": "no"}


class _Copied(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PolicyRow(_Copied):
    kind: Policy
    letter: str | None
    addl_insd: str | None
    subr_wvd: str | None
    policy_number: str | None
    effective: str | None
    expiry: str | None
    each_occurrence: str | None
    aggregate: str | None


class RemarkAnswers(_Copied):
    additional_insured: str | None
    waiver_of_subrogation: str | None


class Boxes(_Copied):
    insured: str | None
    certificate_holder: str | None
    insurers: dict[str, str | None]
    rows: tuple[PolicyRow, ...]
    remarks: RemarkAnswers

    @property
    def has_stray_answer(self) -> bool:
        """Whether a letter was copied for workers' compensation that values() leaves out."""
        return any(
            row.kind == "workers"
            and _answer(row.addl_insd) is not None
            and not _NOT_APPLICABLE.fullmatch(row.subr_wvd or "")
            for row in self.rows
        )

    def values(self) -> dict[FieldName, list[FieldValue]]:
        """Return every value that the boxes state for each field, in the order of the page."""
        values: dict[FieldName, list[FieldValue]] = {name: [] for name in FieldName}
        for name, text in self._texts():
            # A person must be able to confirm it, so the rules for typed values count too.
            if (
                text
                and any(character.isalnum() for character in text)
                and (value := parse_value(name, text)) is not None
                and read_typed_value(name, value_to_text(value)) is not None
            ):
                values[name].append(value)
        return values

    def _texts(self) -> Iterator[tuple[FieldName, str | None]]:
        yield FieldName.INSURED_NAME, self.insured
        yield FieldName.CERTIFICATE_HOLDER, self.certificate_holder
        for row in self.rows:
            if not (policy := POLICY_FIELDS.get(row.kind)):
                continue
            # The model got companies wrong when we asked for them, so our code looks them up.
            letter = (row.letter or "").strip().upper()
            yield FieldName(f"{policy}insurer"), self.insurers.get(letter)
            yield FieldName(f"{policy}policy_number"), row.policy_number
            yield FieldName(f"{policy}effective_date"), _with_century(row.effective)
            yield FieldName(f"{policy}expiry_date"), _with_century(row.expiry)
            if row.kind == "general":
                each = FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT
                yield each, _digits(row.each_occurrence)
                yield FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT, _digits(row.aggregate)
            elif row.kind != "workers":
                yield FieldName(f"{policy}limit"), _digits(row.each_occurrence)
            additional, waiver = row.addl_insd, row.subr_wvd
            if row.kind == "workers":
                # The form prints N/A for an additional insured here. The model mixes up the two.
                if _NOT_APPLICABLE.fullmatch(waiver or ""):
                    waiver = additional
                additional = None
            yield FieldName.ADDITIONAL_INSURED, _answer(additional)
            yield FieldName.WAIVER_OF_SUBROGATION, _answer(waiver)
        yield FieldName.ADDITIONAL_INSURED, _answer(self.remarks.additional_insured)
        yield FieldName.WAIVER_OF_SUBROGATION, _answer(self.remarks.waiver_of_subrogation)


def _with_century(day: str | None) -> str | None:
    return re.sub(r"^(\d{1,2}([/-])\d{1,2}\2)(\d\d)$", r"\g<1>20\3", (day or "").strip()) or None


def _digits(text: str | None) -> str:
    amount = _AMOUNT.fullmatch(text or "")
    return amount[1].replace(",", "") if amount else ""


def _answer(text: str | None) -> str | None:
    return _ANSWERS.get((text or "").strip().upper())
