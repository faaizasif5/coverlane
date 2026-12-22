"""Rules decide with code, never with an LLM. The rest arrive with extraction in Phase 2."""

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


def general_liability_in_force(effective: date, expires: date, as_of: date) -> Finding:
    if as_of < effective:
        outcome, reason = Outcome.ISSUE, f"General liability does not start until {effective}."
    elif as_of > expires:
        outcome, reason = Outcome.ISSUE, f"General liability expired on {expires}."
    else:
        outcome, reason = Outcome.PASS, f"General liability is in force until {expires}."
    return Finding("general_liability_in_force", outcome, reason)
