from datetime import date

import pytest

from coverlane.domain.rules import Outcome, general_liability_in_force

EFFECTIVE = date(2026, 7, 1)
EXPIRES = date(2027, 6, 30)


@pytest.mark.parametrize("as_of", [EFFECTIVE, date(2027, 1, 15), EXPIRES])
def test_a_policy_is_in_force_from_its_first_day_to_its_last(as_of: date) -> None:
    assert general_liability_in_force(EFFECTIVE, EXPIRES, as_of).outcome is Outcome.PASS


def test_an_expired_policy_is_an_issue() -> None:
    finding = general_liability_in_force(EFFECTIVE, EXPIRES, date(2027, 7, 1))

    assert finding.outcome is Outcome.ISSUE
    assert finding.reason == "General liability expired on 2027-06-30."


@pytest.mark.parametrize(
    ("effective", "expires"), [(None, EXPIRES), (EFFECTIVE, None), (None, None)]
)
def test_a_policy_without_both_dates_is_an_issue(
    effective: date | None, expires: date | None
) -> None:
    finding = general_liability_in_force(effective, expires, date(2027, 1, 15))

    assert finding.outcome is Outcome.ISSUE


def test_a_policy_that_has_not_started_is_an_issue() -> None:
    finding = general_liability_in_force(EFFECTIVE, EXPIRES, date(2026, 6, 30))

    assert finding.outcome is Outcome.ISSUE
    assert finding.reason == "General liability does not start until 2026-07-01."
