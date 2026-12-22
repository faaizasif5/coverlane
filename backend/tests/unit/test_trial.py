from datetime import date

import pytest

from coverlane.domain.certificate import ExtractedField, FieldStatus
from evals.trial import Result, passes, score

EXPIRY = ExtractedField(FieldStatus.FOUND, date(2027, 6, 30))
FIVE = ExtractedField(FieldStatus.FOUND, 5)
YES = ExtractedField(FieldStatus.FOUND, True)
MISSING = ExtractedField(FieldStatus.MISSING)
UNCLEAR = ExtractedField(FieldStatus.UNCLEAR)


@pytest.mark.parametrize(
    ("answer", "extracted", "result"),
    [
        ({"status": "found", "value": "2027-06-30"}, EXPIRY, Result.CORRECT),
        ({"status": "found", "value": True}, YES, Result.CORRECT),
        ({"status": "found", "value": 5}, FIVE, Result.CORRECT),
        ({"status": "missing"}, MISSING, Result.CORRECT),
        ({"status": "unclear"}, UNCLEAR, Result.CORRECT),
        ({"status": "found", "value": 5}, UNCLEAR, Result.NEEDS_PERSON),
        ({"status": "missing"}, UNCLEAR, Result.NEEDS_PERSON),
        ({"status": "found", "value": 6}, FIVE, Result.WRONG_VALUE),
        ({"status": "found", "value": False}, YES, Result.WRONG_VALUE),
        ({"status": "missing"}, FIVE, Result.WRONG_VALUE),
        ({"status": "unclear"}, FIVE, Result.WRONG_VALUE),
        ({"status": "found", "value": 5}, MISSING, Result.WRONGLY_MISSING),
        ({"status": "unclear"}, MISSING, Result.WRONGLY_MISSING),
    ],
)
def test_scores_one_field(
    answer: dict[str, object], extracted: ExtractedField, result: Result
) -> None:
    assert score(answer, extracted) is result


@pytest.mark.parametrize(
    ("results", "passed"),
    [
        ([Result.CORRECT] * 9 + [Result.NEEDS_PERSON], True),
        ([Result.CORRECT] * 8 + [Result.NEEDS_PERSON] * 2, False),
        ([Result.CORRECT] * 99 + [Result.WRONG_VALUE], False),
        ([], False),
    ],
)
def test_one_wrong_value_fails_the_model(results: list[Result], passed: bool) -> None:
    assert passes(results) is passed
