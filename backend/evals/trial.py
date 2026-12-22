"""Measures how well Groq's models extract the synthetic certificates.

Usage, from the backend folder: uv run --env-file ../.env python -m evals.trial [label] [model]

Calls Groq once per certificate and model, within the free limits. Saves one file per model in
evals/results. The results show how the models do on our own simple layouts, not on real
certificates. Certificates added after the prompt was written are also counted on their own.
"""

import json
import sys
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from enum import StrEnum
from functools import partial
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from coverlane.application.extraction import extract_fields
from coverlane.application.llm import Llm, LlmError, LlmReply, LlmRequest
from coverlane.domain.certificate import ExtractedField, FieldName, FieldStatus
from coverlane.infrastructure.groq_llm import GroqLlm
from coverlane.infrastructure.pdf_text import read_pdf
from coverlane.settings import load_llm_settings
from evals.certificates import CASES, DATA, Case

MODELS = ("openai/gpt-oss-20b", "openai/gpt-oss-120b")
RESULTS = Path(__file__).parent / "results"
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


def run_model(api_key: str, model: str) -> dict[str, Any]:
    # Many retries, because waiting for the limit per minute is expected here.
    with GroqLlm(api_key, model, timeout_seconds=60, max_retries=8) as llm:
        certificates: list[dict[str, Any]] = []
        for case in CASES:
            certificates.append(run_case(llm, case))
            print(f"{model}: {case.name} done", flush=True)
    results = [result for item in certificates for result in item["fields"].values()]
    unseen = [
        result for item in certificates if item["unseen"] for result in item["fields"].values()
    ]
    return {
        "note": "Synthetic certificates only. Does not show accuracy on real ones.",
        "model": model,
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "passes": passes(results),
        "totals": dict(Counter(results)),
        "totals_unseen": dict(Counter(unseen)),
        "input_tokens": sum(item["input_tokens"] for item in certificates),
        "output_tokens": sum(item["output_tokens"] for item in certificates),
        "certificates": certificates,
    }


def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "trial"
    # One model at a time helps when the other is near its daily limit.
    models = sys.argv[2:] or MODELS
    try:
        api_key = load_llm_settings().groq_api_key.get_secret_value()
    except ValidationError:
        sys.exit("GROQ_API_KEY is not set. Add it to .env, as .env.example explains.")
    RESULTS.mkdir(exist_ok=True)
    # Each model has its own limits, so they can run side by side.
    with ThreadPoolExecutor(len(models)) as executor:
        for summary in executor.map(partial(run_model, api_key), models):
            path = RESULTS / f"{label}-{summary['model'].split('/')[-1]}.json"
            path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
            _print(summary)


def _print(summary: dict[str, Any]) -> None:
    print(f"\n{summary['model']}: {'passes' if summary['passes'] else 'does not pass'}")
    for title, key in (("all", "totals"), ("unseen", "totals_unseen")):
        counts = ", ".join(f"{count} {result}" for result, count in summary[key].items())
        print(f"  {title}: {counts}")
    print(f"  tokens: {summary['input_tokens']} in, {summary['output_tokens']} out")
    for item in summary["certificates"]:
        mistakes = {name: result for name, result in item["fields"].items() if result != "correct"}
        if item["error"] or mistakes:
            print(f"  {item['certificate']}: {item['error'] or mistakes}")


if __name__ == "__main__":
    main()
