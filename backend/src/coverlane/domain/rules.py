"""Rules decide with code, never with an LLM. They use only values a person confirmed."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum


class Outcome(StrEnum):
    PASS = "pass"  # noqa: S105 - not a password
    ISSUE = "issue"
    NEEDS_REVIEW = "needs_review"


@dataclass(frozen=True)
class Finding:
    rule: str
    outcome: Outcome
    reason: str


def general_liability_in_force(
    effective: date | None, expires: date | None, as_of: date
) -> Finding:
    if effective is None or expires is None:
        outcome, reason = (
            Outcome.ISSUE,
            "The general liability dates are missing.",
        )
    elif as_of < effective:
        outcome, reason = Outcome.ISSUE, f"General liability does not start until {effective}."
    elif as_of > expires:
        outcome, reason = Outcome.ISSUE, f"General liability expired on {expires}."
    else:
        outcome, reason = Outcome.PASS, f"General liability is in force until {expires}."
    return Finding("general_liability_in_force", outcome, reason)
