"""Compares what a model reads with what the synthetic certificates say."""

import json
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from coverlane.application.extraction import extract_fields
from coverlane.application.llm import Llm, LlmError, LlmProblem, LlmReply, LlmRequest
from coverlane.domain.certificate import ExtractedField, FieldName, FieldStatus
from coverlane.infrastructure.pdf_text import read_pdf
from evals.certificates import DATA, Case

type Summary = dict[str, Any]

RESULTS = Path(__file__).parent / "results"
NOTE = "Synthetic certificates only. Does not show accuracy on real ones."
MIN_CORRECT = 0.9


class Result(StrEnum):
    CORRECT = "correct"
    NEEDS_PERSON = "needs_person"
    # Accepted, but not what the certificate says. The worst mistake, because nobody would look.
    WRONG_VALUE = "wrong_value"
    WRONGLY_MISSING = "wrongly_missing"
    NO_REPLY = "no_reply"


class RecordingLlm:
    """Passes requests on and keeps the last reply."""

    def __init__(self, llm: Llm) -> None:
        self._llm = llm
        self.reply: LlmReply | None = None

    def complete(self, request: LlmRequest) -> LlmReply:
        self.reply = None
        self.reply = self._llm.complete(request)
        return self.reply


def score(answer: Mapping[str, object], extracted: ExtractedField) -> Result:
    if extracted.status is FieldStatus.FOUND:
        same = answer["status"] == "found" and str(extracted.value) == str(answer["value"])
        return Result.CORRECT if same else Result.WRONG_VALUE
    if extracted.status == answer["status"]:
        return Result.CORRECT
    if extracted.status is FieldStatus.MISSING:
        return Result.WRONGLY_MISSING
    return Result.NEEDS_PERSON


def passes(results: Sequence[Result]) -> bool:
    if not results or Result.WRONG_VALUE in results:
        return False
    return results.count(Result.CORRECT) / len(results) >= MIN_CORRECT


def run_case(llm: Llm, case: Case) -> dict[str, Any]:
    name = case.name
    answers = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))["fields"]
    document = read_pdf((DATA / f"{name}.pdf").read_bytes())
    recording = RecordingLlm(llm)
    started = time.monotonic()
    error = None
    try:
        fields = extract_fields(recording, document)
        results = {field: score(answers[field], fields[field]) for field in FieldName}
    except LlmError as problem:
        error = str(problem)
        results = dict.fromkeys(FieldName, Result.NO_REPLY)
    reply = recording.reply
    return {
        "certificate": name,
        "unseen": case.unseen,
        "error": error,
        "input_tokens": reply.input_tokens if reply else 0,
        "output_tokens": reply.output_tokens if reply else 0,
        "seconds_with_waiting": round(time.monotonic() - started, 1),
        "fields": results,
        "reply": reply.text if reply else None,
    }


def run_model(llm: Llm, model: str, cases: Sequence[Case]) -> Summary:
    certificates: list[dict[str, Any]] = []
    for case in cases:
        certificates.append(run_case(llm, case))
        print(f"{model}: {case.name} done", flush=True)
    results = [result for item in certificates for result in item["fields"].values()]
    unseen = [
        result for item in certificates if item["unseen"] for result in item["fields"].values()
    ]
    return {
        "note": NOTE,
        "model": model,
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "passes": passes(results),
        "totals": dict(Counter(results)),
        "totals_unseen": dict(Counter(unseen)),
        "per_field": _per_field(certificates),
        "per_field_unseen": _per_field([item for item in certificates if item["unseen"]]),
        "input_tokens": sum(item["input_tokens"] for item in certificates),
        "output_tokens": sum(item["output_tokens"] for item in certificates),
        "certificates": certificates,
    }


def _per_field(certificates: Sequence[dict[str, Any]]) -> dict[str, dict[str, float]]:
    """Return each field's share of correct results, and how often each result occurred."""
    if not certificates:
        return {}
    counts = {name: Counter(item["fields"][name] for item in certificates) for name in FieldName}
    return {
        name: {"accuracy": round(count[Result.CORRECT] / count.total(), 3), **count}
        for name, count in counts.items()
    }


def is_complete(certificates: Sequence[dict[str, Any]]) -> bool:
    """An outage or a limit is not the model's mistake, but an unusable reply is."""
    return all(item["error"] in (None, LlmProblem.INVALID_REPLY) for item in certificates)


def save(path: Path, summary: Summary) -> None:
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
