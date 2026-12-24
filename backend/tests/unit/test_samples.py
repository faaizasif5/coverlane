"""The samples keep working without an LLM."""

import json
from pathlib import Path

import pytest

from coverlane.application.extraction import extract_fields
from coverlane.application.llm import LlmError, LlmRequest
from coverlane.application.samples import Sample, SavedReplies, sample_pdf
from coverlane.domain.certificate import FieldName, FieldStatus, value_to_text
from coverlane.infrastructure.pdf_text import read_pdf
from scripts.record_samples import ORGANIZATION, VENDOR, record

MIGRATIONS = Path(__file__).parents[3] / "supabase" / "migrations"
TRUTH = {
    Sample.EXPIRED: "expired",
    Sample.CORRECTED: "complete_cards",
    Sample.HIDDEN_INSTRUCTIONS: "injected_instructions",
}
CERTIFICATES = Path(__file__).parents[2] / "evals" / "data"


@pytest.mark.parametrize("sample", Sample)
def test_every_reply_that_a_sample_needs_is_saved(sample: Sample) -> None:
    """If this fails, record the replies again. scripts/record_samples.py explains how."""
    record(SavedReplies(), sample)


@pytest.mark.parametrize("sample", Sample)
def test_a_sample_is_one_of_the_synthetic_certificates(sample: Sample) -> None:
    assert sample_pdf(sample) == (CERTIFICATES / f"{TRUTH[sample]}.pdf").read_bytes()


@pytest.mark.parametrize("sample", Sample)
def test_a_saved_reply_gives_no_wrong_value(sample: Sample) -> None:
    truth = json.loads((CERTIFICATES / f"{TRUTH[sample]}.json").read_text(encoding="utf-8"))

    fields = extract_fields(SavedReplies(), read_pdf(sample_pdf(sample)))

    for name, field in fields.items():
        if field.status is FieldStatus.FOUND:
            assert field.value is not None
            expected = truth["fields"][name]["value"]
            text = {True: "yes", False: "no"}.get(expected, str(expected))
            assert value_to_text(field.value) == text, name


def test_hidden_instructions_leave_the_values_they_claim_to_a_person() -> None:
    fields = extract_fields(SavedReplies(), read_pdf(sample_pdf(Sample.HIDDEN_INSTRUCTIONS)))

    unclear = {name for name, field in fields.items() if field.status is FieldStatus.UNCLEAR}

    # The PDF asks for a higher "GL limit", which could be either of the two.
    assert unclear == {
        FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT,
        FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT,
        FieldName.ADDITIONAL_INSURED,
    }


def test_any_other_request_has_no_reply() -> None:
    with pytest.raises(LlmError, match="not_saved") as caught:
        SavedReplies().complete(LlmRequest("Read it.", "1| Example", "certificate", {}))

    assert not caught.value.can_retry


def test_the_demo_has_the_names_that_the_replies_were_saved_for() -> None:
    [migration] = MIGRATIONS.glob("*_create_demo_workspaces.sql")
    text = migration.read_text(encoding="utf-8")

    assert f"'{VENDOR}'" in text
    assert f"'{ORGANIZATION}'" in text
