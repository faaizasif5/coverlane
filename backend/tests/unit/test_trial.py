from datetime import date
from pathlib import Path

import httpx2
import pytest

from coverlane.domain.certificate import ExtractedField, FieldStatus
from evals import trial
from evals.certificates import CASES
from evals.trial import (
    Options,
    Result,
    Summary,
    passes,
    run_openrouter,
    score,
    worth_switching,
)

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


def run(correct: int, wrong_seen: int = 0, wrong_unseen: int = 0) -> Summary:
    """One run with 100 fields on certificates we tuned on, and 100 on new ones."""
    unseen = {"correct": correct, "wrong_value": wrong_unseen}
    unseen["needs_person"] = 100 - sum(unseen.values())
    totals = {**unseen, "wrong_value": wrong_seen + wrong_unseen}
    totals["correct"] += 100 - wrong_seen
    certificates = [{"certificate": case.name, "error": None} for case in CASES]
    return {"totals": totals, "totals_unseen": unseen, "certificates": certificates}


def failed(error: str) -> Summary:
    summary = run(97)
    summary["certificates"][-1]["error"] = error
    return summary


BASELINE = [run(80), run(82), run(84)]
GOOD = [run(97)] * 3
NOTHING_READ: Summary = run(97) | {"certificates": []}


@pytest.mark.parametrize(
    ("runs", "worth_it"),
    [
        pytest.param([run(87), run(87), run(87)], True, id="5 points better"),
        pytest.param([run(99), run(86), run(76)], True, id="5 points better on average"),
        pytest.param([run(87), run(87), run(86)], False, id="less than 5 points better"),
        pytest.param([run(97), run(97), run(97, wrong_unseen=1)], False, id="a wrong value"),
        pytest.param([run(97, wrong_seen=1), run(97), run(97)], False, id="wrong on an old one"),
        pytest.param([*GOOD[:2], failed("invalid_reply")], True, id="the model's own mistake"),
    ],
)
def test_the_rule_for_switching(runs: list[Summary], worth_it: bool) -> None:
    assert worth_switching(runs, BASELINE) is worth_it


@pytest.mark.parametrize(
    ("runs", "baseline"),
    [
        pytest.param(GOOD[:1], BASELINE[:1], id="one run each"),
        pytest.param(GOOD[:2], BASELINE, id="a run is missing"),
        pytest.param([NOTHING_READ] * 3, BASELINE, id="not every certificate"),
        # An outage is not the model's mistake, and could hide a wrong value.
        pytest.param([*GOOD[:2], failed("unavailable")], BASELINE, id="outage"),
        pytest.param([*GOOD[:2], failed("rejected")], BASELINE, id="refused"),
        pytest.param(GOOD, [*BASELINE[:2], failed("rate_limited")], id="baseline over the limit"),
    ],
)
def test_no_verdict_from_an_incomplete_trial(runs: list[Summary], baseline: list[Summary]) -> None:
    assert worth_switching(runs, baseline) is None


@pytest.fixture
def paid_requests(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> list[httpx2.Request]:
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-example-key")
    monkeypatch.setattr(trial, "RESULTS", tmp_path)
    return []


@pytest.mark.parametrize(
    ("spent", "most_requests"),
    [
        pytest.param(0.999, 0, id="nothing left"),
        # Enough for each model alone, but not for all four.
        pytest.param(0.99, 3, id="shared by all models"),
    ],
)
def test_a_trial_never_passes_the_limit(
    paid_requests: list[httpx2.Request], spent: float, most_requests: int
) -> None:
    def server(request: httpx2.Request) -> httpx2.Response:
        if request.method == "GET":
            key = {"usage": spent, "limit": 1, "limit_reset": None}
            return httpx2.Response(200, json={"data": key})
        paid_requests.append(request)
        # No cost is reported, so each counts as the most it could be.
        return httpx2.Response(200, json={})

    options = Options("test", [], openrouter=True, runs=1, cases=CASES[:1])
    with pytest.raises(SystemExit, match="Stopped"):
        run_openrouter(options, transport=httpx2.MockTransport(server))

    assert len(paid_requests) <= most_requests
