"""What the result of a check means on a later day, and compared with an earlier check."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from coverlane.domain.certificate import FieldName, FieldValue
from coverlane.domain.rules import REQUIRED_POLICIES, Finding, Outcome, Rule

_SOON = timedelta(days=30)


class Standing(StrEnum):
    """In the order a person should look at them."""

    ISSUES_FOUND = "issues_found"
    EXPIRING_SOON = "expiring_soon"
    NO_ISSUES_FOUND = "no_issues_found"


@dataclass(frozen=True)
class Changes:
    """Rules, in their order."""

    fixed: list[Rule]
    still_open: list[Rule]
    new: list[Rule]


def standing_on(
    today: date,
    findings: Iterable[Finding],
    confirmed: Mapping[FieldName, FieldValue | None],
    *,
    as_of: date,
) -> tuple[Standing, list[str]]:
    """Return how a certificate stands today, and why.

    The findings are only about the date it was checked for, and its policies can expire later.
    """
    issues = [finding.reason for finding in findings if finding.outcome is Outcome.ISSUE]
    expiring: list[str] = []
    for policy in REQUIRED_POLICIES:
        expires = confirmed.get(policy.expiry_date)
        # A missing date, or one before the check, is already among the findings.
        if not isinstance(expires, date) or expires < as_of:
            continue
        label = policy.label.capitalize()
        if expires < today:
            issues.append(f"{label} has expired since, on {expires}.")
        elif expires <= today + _SOON:
            expiring.append(f"{label} expires on {expires}.")
    if issues:
        return Standing.ISSUES_FOUND, issues
    if expiring:
        return Standing.EXPIRING_SOON, expiring
    return Standing.NO_ISSUES_FOUND, []


def changes_between(earlier: Iterable[Finding], later: Iterable[Finding]) -> Changes:
    before, after = _open_rules(earlier), _open_rules(later)
    return Changes(
        fixed=[rule for rule in Rule if rule in before - after],
        still_open=[rule for rule in Rule if rule in before & after],
        new=[rule for rule in Rule if rule in after - before],
    )


def _open_rules(findings: Iterable[Finding]) -> set[Rule]:
    return {finding.rule for finding in findings if finding.outcome is Outcome.ISSUE}
