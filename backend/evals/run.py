"""Measures the model the app uses: how well it reads certificates and writes emails.

Usage, from the project folder: pnpm eval

Calls Groq once per certificate and email, within its free limits, and takes several minutes.
Saves accuracy per field in evals/results. The certificates are synthetic, so the results do not
show accuracy on real ones. Held-out certificates are also counted on their own. Never tune a
prompt or a check on them.
"""

import json
import sys
from collections import Counter
from collections.abc import Sequence
from datetime import UTC, date, datetime
from typing import Any

from pydantic import ValidationError

from coverlane.application.email_writer import Brief, write_email
from coverlane.application.errors import CheckError
from coverlane.application.llm import Llm, LlmProblem
from coverlane.domain.certificate import FieldName, FieldValue, value_from_text, value_to_text
from coverlane.domain.rules import Expected, Outcome, Requirements, check_certificate
from coverlane.infrastructure.groq_llm import GroqLlm
from coverlane.settings import load_llm_settings
from evals.certificates import CASES, DATA, Case
from evals.scoring import NOTE, RESULTS, Summary, is_complete, run_model, save

_AS_OF = date(2027, 1, 15)
_EXPECTED = Expected(
    vendor_name="Northwind Example Roofing LLC",
    organization_name="Sample General Contractors Inc.",
    requirements=Requirements(
        general_liability_each_occurrence=1_000_000,
        general_liability_aggregate=2_000_000,
        auto_liability=1_000_000,
        additional_insured=True,
    ),
)
_WRITTEN = "passed_checks"


def main() -> None:
    try:
        settings = load_llm_settings()
    except ValidationError:
        sys.exit("GROQ_API_KEY is not set. Add it to .env, as .env.example explains.")
    # Many retries, because waiting for the limit per minute is expected here.
    with GroqLlm(
        settings.groq_api_key.get_secret_value(),
        settings.groq_model,
        timeout_seconds=60,
        max_retries=8,
    ) as llm:
        summary = evaluate(llm, settings.groq_model, CASES)
    # With the time, so a second run never replaces the first.
    time = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%SZ")
    path = RESULTS / f"eval-{time}-{settings.groq_model.split('/')[-1]}.json"
    save(path, summary)
    _print(summary)
    print(f"\nSaved in {path}")


def evaluate(llm: Llm, model: str, cases: Sequence[Case]) -> Summary:
    extraction = run_model(llm, model, cases)
    emails = [_write(llm, case.name, issues) for case in cases if (issues := issues_of(case.name))]
    limits = {LlmProblem.RATE_LIMITED, LlmProblem.UNAVAILABLE, LlmProblem.REJECTED}
    return {
        "note": NOTE,
        "model": model,
        "complete": is_complete(extraction["certificates"])
        and not any(email["result"] in limits for email in emails),
        "extraction": extraction,
        "drafts": {
            "totals": dict(Counter(email["result"] for email in emails)),
            "emails": emails,
        },
    }


def issues_of(name: str) -> tuple[str, ...]:
    """Return what the rules find if a person confirms the known values.

    A field that the certificate contradicts itself about is confirmed as not stated.
    """
    answers = json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))["fields"]
    fields = {field: _confirmed(field, answers[field]) for field in FieldName}
    findings = check_certificate(fields, _EXPECTED, _AS_OF)
    return tuple(finding.reason for finding in findings if finding.outcome is Outcome.ISSUE)


def _confirmed(field: FieldName, answer: dict[str, Any]) -> FieldValue | None:
    if answer["status"] != "found":
        return None
    return value_from_text(field, value_to_text(answer["value"]))


def _write(llm: Llm, name: str, issues: tuple[str, ...]) -> dict[str, Any]:
    email = None
    try:
        email = write_email(llm, Brief(_EXPECTED.vendor_name, _EXPECTED.organization_name, issues))
        result = _WRITTEN
    except CheckError as problem:
        result = problem.reason
    print(f"{name}: email {result}", flush=True)
    return {
        "certificate": name,
        "issues": issues,
        "result": result,
        "subject": email.subject if email else None,
        "body": email.body if email else None,
    }


def _print(summary: Summary) -> None:
    extraction = summary["extraction"]
    held_out = extraction["per_field_unseen"]
    if not summary["complete"]:
        print("\nINCOMPLETE: Groq was unavailable or over its limit, so do not use these numbers.")
    print(f"\n{'handled correctly':<42}{'all':>6}{'held out':>10}")
    for name, counts in extraction["per_field"].items():
        rest = f"{held_out[name]['accuracy']:>10.0%}" if held_out else ""
        print(f"{name:<42}{counts['accuracy']:>6.0%}{rest}")
    print("This includes contradictions that were correctly left to a person.")
    print(f"\nall fields: {extraction['totals']}")
    print(f"held out: {extraction['totals_unseen']}")
    print(f"emails: {summary['drafts']['totals']}")


if __name__ == "__main__":
    main()
