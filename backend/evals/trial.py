"""Measures how well models extract the synthetic certificates.

Usage, from the backend folder:

uv run --env-file ../.env python -m evals.trial <label> [model ...]
    Calls Groq once per certificate and model, within the free limits.
uv run --env-file ../.env python -m evals.trial <label> [model ...] --openrouter --runs 3
    Calls paid models on OpenRouter, and applies the rule in ADR 11. Costs money, and stops
    before the key has spent $1 in total. Add --first 1 to try one certificate.

Saves one file per model and run in evals/results. The results show how the models do on our own
simple layouts, not on real certificates. Certificates that nothing was tuned on are also counted
on their own.
"""

import argparse
import json
import sys
import time
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Any, NamedTuple

import httpx2
from pydantic import ValidationError

from coverlane.application.extraction import extract_fields
from coverlane.application.llm import Llm, LlmError, LlmProblem, LlmReply, LlmRequest
from coverlane.domain.certificate import ExtractedField, FieldName, FieldStatus
from coverlane.infrastructure.groq_llm import GroqLlm
from coverlane.infrastructure.pdf_text import read_pdf
from coverlane.settings import load_llm_settings
from evals.certificates import CASES, DATA, Case
from evals.openrouter_llm import (
    Budget,
    BudgetError,
    KeyLimitError,
    OpenRouterLlm,
    OpenRouterSettings,
    PaidModel,
    spent_by_key,
)

type Summary = dict[str, Any]

GROQ_MODELS = ("openai/gpt-oss-20b", "openai/gpt-oss-120b")
# Prices and hosts were checked on 2026-12-23. The first is the model and host the app uses.
PAID_MODELS = (
    PaidModel("openai/gpt-oss-120b", "groq", 0.33, 0.71, temperature=True),
    PaidModel("openai/gpt-6-luna", "openai", 0.10, 0.50, temperature=False),
    PaidModel("anthropic/claude-haiku-5.5", "google-vertex/global", 0.10, 0.50, temperature=False),
    PaidModel("deepseek/deepseek-v4.1-flash-1214", "fireworks", 0.15, 0.60, temperature=True),
)
MAX_DOLLARS = 1.0
# The key's own limit, which still holds if two trials run at once.
MAX_KEY_LIMIT = 5.0
RESULTS = Path(__file__).parent / "results"
MIN_CORRECT = 0.9
MIN_POINTS_BETTER = 5
RUNS_TO_COMPARE = 3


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


def worth_switching(runs: Sequence[Summary], baseline: Sequence[Summary]) -> bool | None:
    """The rule in ADR 11, written before any paid model was called.

    None means the trial is incomplete, so the rule cannot be applied.
    """
    if not _is_complete(runs) or not _is_complete(baseline):
        return None
    if any(run["totals"].get("wrong_value") for run in runs):
        return False
    # Whole numbers, because rounding could tip a result of exactly 5 points.
    correct, fields = _unseen(runs)
    baseline_correct, baseline_fields = _unseen(baseline)
    better = correct * baseline_fields - baseline_correct * fields
    return better * 100 >= MIN_POINTS_BETTER * fields * baseline_fields


def _is_complete(runs: Sequence[Summary]) -> bool:
    # An outage is not the model's mistake, but an unusable reply is.
    acceptable = (None, LlmProblem.INVALID_REPLY)
    return len(runs) == RUNS_TO_COMPARE and all(
        [item["certificate"] for item in run["certificates"]] == [case.name for case in CASES]
        and all(item["error"] in acceptable for item in run["certificates"])
        for run in runs
    )


def _unseen(runs: Sequence[Summary]) -> tuple[int, int]:
    totals = Counter[str]()
    for run in runs:
        totals.update(run["totals_unseen"])
    return totals["correct"], totals.total()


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


class Options(NamedTuple):
    label: str
    models: list[str]
    openrouter: bool
    runs: int
    cases: Sequence[Case]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("models", nargs="*")
    parser.add_argument("--openrouter", action="store_true")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--first", type=int, default=len(CASES))
    args = parser.parse_args()
    options = Options(args.label, args.models, args.openrouter, args.runs, CASES[: args.first])
    RESULTS.mkdir(exist_ok=True)
    if options.openrouter:
        run_openrouter(options)
    else:
        _run_groq(options)


def _run_groq(options: Options) -> None:
    try:
        api_key = load_llm_settings().groq_api_key.get_secret_value()
    except ValidationError:
        sys.exit("GROQ_API_KEY is not set. Add it to .env, as .env.example explains.")

    def run(model: str) -> Summary:
        # Many retries, because waiting for the limit per minute is expected here.
        with GroqLlm(api_key, model, timeout_seconds=60, max_retries=8) as llm:
            return _save(options.label, run_model(llm, model, options.cases))

    # One model at a time helps when the other is near its daily limit.
    models = options.models or GROQ_MODELS
    # Each model has its own limits, so they can run side by side.
    with ThreadPoolExecutor(len(models)) as executor:
        for summary in executor.map(run, models):
            _print(summary)


def run_openrouter(options: Options, transport: httpx2.BaseTransport | None = None) -> None:
    try:
        settings = OpenRouterSettings()  # pyright: ignore[reportCallIssue]
    except ValidationError:
        sys.exit("OPENROUTER_API_KEY is not set. Add it to .env, as .env.example explains.")
    api_key = settings.openrouter_api_key.get_secret_value()
    try:
        budget = Budget(MAX_DOLLARS, spent_by_key(api_key, MAX_KEY_LIMIT, transport=transport))
    except KeyLimitError:
        sys.exit(f"The key needs a credit limit of at most ${MAX_KEY_LIMIT:.0f} that never resets.")
    models = [model for model in PAID_MODELS if model.name in (options.models or [model.name])]

    def run(job: tuple[PaidModel, int]) -> Summary:
        model, number = job
        with OpenRouterLlm(api_key, model, budget, transport=transport) as llm:
            summary = run_model(llm, model.name, options.cases)
        summary |= {
            "run": number,
            "dollars": llm.cost,
            "served_by": sorted(llm.served_by),
            "http_errors": dict(llm.http_errors),
        }
        return _save(f"{options.label}-run{number}", summary)

    jobs = [(model, number) for model in models for number in range(1, options.runs + 1)]
    try:
        with ThreadPoolExecutor(len(jobs)) as executor:
            summaries = list(executor.map(run, jobs))
    except BudgetError:
        sys.exit(f"Stopped, because the next request could take the total over ${MAX_DOLLARS}.")
    for summary in summaries:
        _print(summary)
    print(f"\nSpent by this key in total: ${budget.spent:.4f}")
    runs = {
        model.name: [summary for summary in summaries if summary["model"] == model.name]
        for model in models
    }
    if baseline := runs.pop(PAID_MODELS[0].name, None):
        for name, candidate in runs.items():
            verdicts = {
                True: "meets the rule for switching",
                False: "does not meet the rule for switching",
                None: "cannot be judged, because the trial is incomplete",
            }
            print(f"{name}: {verdicts[worth_switching(candidate, baseline)]}")


def _save(label: str, summary: Summary) -> Summary:
    path = RESULTS / f"{label}-{summary['model'].split('/')[-1]}.json"
    path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8", newline="\n")
    return summary


def _print(summary: Summary) -> None:
    print(f"\n{summary['model']}: {'passes' if summary['passes'] else 'does not pass'}")
    for title, key in (("all", "totals"), ("unseen", "totals_unseen")):
        counts = ", ".join(f"{count} {result}" for result, count in summary[key].items())
        print(f"  {title}: {counts}")
    print(f"  tokens: {summary['input_tokens']} in, {summary['output_tokens']} out")
    if "dollars" in summary:
        print(f"  ${summary['dollars']:.4f}, {', '.join(summary['served_by'])}")
        print(f"  HTTP errors, including retried ones: {summary['http_errors'] or 'none'}")
    for item in summary["certificates"]:
        mistakes = {name: result for name, result in item["fields"].items() if result != "correct"}
        if item["error"] or mistakes:
            print(f"  {item['certificate']}: {item['error'] or mistakes}")


if __name__ == "__main__":
    main()
