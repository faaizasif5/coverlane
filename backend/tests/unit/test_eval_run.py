"""The eval command, with a fake LLM that answers from the known values."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

from coverlane.application.llm import LlmError, LlmProblem, LlmReply, LlmRequest
from coverlane.domain.certificate import FieldName
from evals import run
from evals.certificates import CASES, DATA
from evals.run import evaluate, issues_of, main

TWO = [case for case in CASES if case.name in ("complete_table", "grid_two_policies")]


def answers(name: str) -> dict[str, Any]:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))["fields"]


class BadLlm:
    """Reports only a company that is not on the certificate, and writes a bad email."""

    def complete(self, request: LlmRequest) -> LlmReply:
        place = {"field": "insured_name", "value": "Nobody", "quote": "Nobody", "line": 1}
        answer = json.dumps({"places": [place]})
        text = answer if request.schema_name == "certificate" else "not JSON"
        return LlmReply(text, input_tokens=100, output_tokens=10)


class NoLlm:
    def complete(self, request: LlmRequest) -> LlmReply:
        raise LlmError(LlmProblem.RATE_LIMITED)


def test_results_are_counted_for_each_field_and_for_held_out_certificates() -> None:
    summary = evaluate(BadLlm(), "example/model", TWO)

    fields = summary["extraction"]["per_field"]
    assert set(fields) == set(FieldName)
    # Never stated on the second certificate, so an answer without it is right half of the time.
    waiver = fields[FieldName.WAIVER_OF_SUBROGATION]
    assert waiver["accuracy"] == 0.5
    assert waiver["correct"] == 1
    held_out = summary["extraction"]["per_field_unseen"]
    assert held_out[FieldName.WAIVER_OF_SUBROGATION] == {"accuracy": 1.0, "correct": 1}
    assert summary["complete"] is True


def test_drafts_are_counted_by_what_was_wrong_with_them() -> None:
    summary = evaluate(BadLlm(), "example/model", TWO)

    # Only the second has issues, because it is for other companies and has no auto policy.
    assert summary["drafts"]["totals"] == {"invalid_reply": 1}
    (email,) = summary["drafts"]["emails"]
    assert email["certificate"] == "grid_two_policies"
    assert email["issues"] == issues_of("grid_two_policies")
    assert email["body"] is None


def test_a_run_that_hit_the_limit_is_marked_incomplete() -> None:
    summary = evaluate(NoLlm(), "example/model", TWO)

    assert summary["complete"] is False


def test_issues_come_from_the_known_values_not_from_the_model() -> None:
    assert issues_of("complete_table") == ()
    assert "General liability expired on 2026-02-28." in issues_of("expired")
    assert answers("expired")["general_liability_expiry_date"]["value"] == "2026-02-28"


def test_the_command_saves_a_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    class FakeGroq(BadLlm):
        def __init__(self, *_arguments: object, **_options: object) -> None:
            pass

        def __enter__(self) -> "FakeGroq":
            return self

        def __exit__(self, *_error: object) -> None:
            pass

    monkeypatch.setenv("GROQ_API_KEY", "example")
    monkeypatch.setenv("GROQ_MODEL", "example/model")
    monkeypatch.setattr(run, "GroqLlm", FakeGroq)
    monkeypatch.setattr(run, "RESULTS", tmp_path)
    monkeypatch.setattr(run, "CASES", TWO)

    main()

    (file,) = tmp_path.iterdir()
    assert re.fullmatch(r"eval-\d{4}-\d\d-\d\dT\d{6}Z-model\.json", file.name)
    printed = capsys.readouterr().out
    # An unclear field that is reported as unclear counts too, although a person must resolve it.
    assert "handled correctly" in printed
    assert "without a person" not in printed
    saved = json.loads(file.read_text(encoding="utf-8"))
    assert "Synthetic" in saved["note"]
    assert set(saved["extraction"]["per_field"]) == set(FieldName)
