"""Compares paid models on OpenRouter with the app's, by the rule in ADR 11.

Usage, from the backend folder. It costs money, and stops before the key has spent $1 in total:

uv run --env-file ../.env python -m evals.trial <label> [model ...] --runs 3
    Add --first 1 to try one certificate.

Saves one file per model and run in evals/results. The results show how the models do on our own
simple layouts, not on real certificates. For the model the app uses, see evals/run.py.
"""

import argparse
import sys
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

import httpx2
from pydantic import ValidationError

from evals.certificates import CASES, Case
from evals.openrouter_llm import (
    Budget,
    BudgetError,
    KeyLimitError,
    OpenRouterLlm,
    OpenRouterSettings,
    PaidModel,
    spent_by_key,
)
from evals.scoring import RESULTS, Summary, is_complete, run_model, save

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
MIN_POINTS_BETTER = 5
RUNS_TO_COMPARE = 3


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
    return len(runs) == RUNS_TO_COMPARE and all(
        [item["certificate"] for item in run["certificates"]] == [case.name for case in CASES]
        and is_complete(run["certificates"])
        for run in runs
    )


def _unseen(runs: Sequence[Summary]) -> tuple[int, int]:
    totals = Counter[str]()
    for run in runs:
        totals.update(run["totals_unseen"])
    return totals["correct"], totals.total()


class Options(NamedTuple):
    label: str
    models: list[str]
    runs: int
    cases: Sequence[Case]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("label")
    parser.add_argument("models", nargs="*")
    parser.add_argument("--runs", type=int, default=1)
    parser.add_argument("--first", type=int, default=len(CASES))
    args = parser.parse_args()
    run_openrouter(Options(args.label, args.models, args.runs, CASES[: args.first]))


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
    save(RESULTS / f"{label}-{summary['model'].split('/')[-1]}.json", summary)
    return summary


def _print(summary: Summary) -> None:
    print(f"\n{summary['model']}: {'passes' if summary['passes'] else 'does not pass'}")
    for title, key in (("all", "totals"), ("unseen", "totals_unseen")):
        counts = ", ".join(f"{count} {result}" for result, count in summary[key].items())
        print(f"  {title}: {counts}")
    print(f"  tokens: {summary['input_tokens']} in, {summary['output_tokens']} out")
    print(f"  ${summary['dollars']:.4f}, {', '.join(summary['served_by'])}")
    print(f"  HTTP errors, including retried ones: {summary['http_errors'] or 'none'}")
    for item in summary["certificates"]:
        mistakes = {name: result for name, result in item["fields"].items() if result != "correct"}
        if item["error"] or mistakes:
            print(f"  {item['certificate']}: {item['error'] or mistakes}")


if __name__ == "__main__":
    main()
