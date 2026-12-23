from datetime import date

import pytest

from coverlane.domain.certificate import FieldName
from coverlane.domain.rules import Finding, Outcome, Rule
from coverlane.domain.standing import Changes, Standing, changes_between, standing_on

CHECKED_FOR = date(2027, 1, 1)
TODAY = date(2027, 6, 1)
LATER = date(2028, 1, 1)


def expiring(**dates: date | None) -> dict[FieldName, date | None]:
    """Confirmed expiry dates. Policies that are not named expire much later."""
    names = {
        "general_liability": FieldName.GENERAL_LIABILITY_EXPIRY_DATE,
        "workers_compensation": FieldName.WORKERS_COMPENSATION_EXPIRY_DATE,
        "auto_liability": FieldName.AUTO_LIABILITY_EXPIRY_DATE,
        "umbrella": FieldName.UMBRELLA_EXPIRY_DATE,
    }
    return {field: dates.get(name, LATER) for name, field in names.items()}


def issue(rule: Rule, reason: str = "Something is wrong.") -> Finding:
    return Finding(rule, Outcome.ISSUE, reason, ())


def passed(rule: Rule) -> Finding:
    return Finding(rule, Outcome.PASS, "Fine.", ())


@pytest.mark.parametrize(
    ("expiry", "standing", "reasons"),
    [
        (
            date(2027, 5, 31),
            Standing.ISSUES_FOUND,
            ["General liability has expired since, on 2027-05-31."],
        ),
        # Still in force on its last day.
        (TODAY, Standing.EXPIRING_SOON, ["General liability expires on 2027-06-01."]),
        (date(2027, 7, 1), Standing.EXPIRING_SOON, ["General liability expires on 2027-07-01."]),
        (date(2027, 7, 2), Standing.NO_ISSUES_FOUND, []),
    ],
)
def test_a_passing_certificate_can_expire_later(
    expiry: date, standing: Standing, reasons: list[str]
) -> None:
    findings = [passed(rule) for rule in Rule]

    assert standing_on(TODAY, findings, expiring(general_liability=expiry), as_of=CHECKED_FOR) == (
        standing,
        reasons,
    )


def test_every_required_policy_counts_but_an_umbrella_does_not() -> None:
    soon = date(2027, 6, 10)
    dates = expiring(workers_compensation=soon, auto_liability=soon, umbrella=soon)

    assert standing_on(TODAY, [], dates, as_of=CHECKED_FOR) == (
        Standing.EXPIRING_SOON,
        ["Workers' compensation expires on 2027-06-10.", "Auto liability expires on 2027-06-10."],
    )
    assert standing_on(TODAY, [], expiring(umbrella=soon), as_of=CHECKED_FOR) == (
        Standing.NO_ISSUES_FOUND,
        [],
    )


def test_issues_come_before_a_policy_that_expires_soon() -> None:
    findings = [
        issue(Rule.INSURED_NAME, "Wrong name."),
        passed(Rule.CERTIFICATE_HOLDER),
        issue(Rule.ADDITIONAL_INSURED, "Not stated."),
    ]
    dates = expiring(general_liability=date(2027, 6, 10), auto_liability=date(2027, 5, 1))

    assert standing_on(TODAY, findings, dates, as_of=CHECKED_FOR) == (
        Standing.ISSUES_FOUND,
        ["Wrong name.", "Not stated.", "Auto liability has expired since, on 2027-05-01."],
    )


def test_a_policy_that_had_already_expired_is_not_reported_twice() -> None:
    reason = "General liability expired on 2026-12-31."
    findings = [issue(Rule.GENERAL_LIABILITY_IN_FORCE, reason)]
    dates = expiring(general_liability=date(2026, 12, 31))

    assert standing_on(TODAY, findings, dates, as_of=CHECKED_FOR) == (
        Standing.ISSUES_FOUND,
        [reason],
    )


def test_a_missing_date_is_left_to_the_rules() -> None:
    dates: dict[FieldName, date | None] = expiring(general_liability=None)
    del dates[FieldName.AUTO_LIABILITY_EXPIRY_DATE]

    assert standing_on(TODAY, [], dates, as_of=CHECKED_FOR)[0] is Standing.NO_ISSUES_FOUND


def test_changes_since_an_earlier_check() -> None:
    earlier = [
        issue(Rule.GENERAL_LIABILITY_IN_FORCE),
        issue(Rule.INSURED_NAME),
        passed(Rule.AUTO_LIABILITY),
        passed(Rule.CERTIFICATE_HOLDER),
    ]
    later = [
        passed(Rule.GENERAL_LIABILITY_IN_FORCE),
        issue(Rule.INSURED_NAME),
        issue(Rule.AUTO_LIABILITY),
        passed(Rule.CERTIFICATE_HOLDER),
    ]

    assert changes_between(earlier, later) == Changes(
        fixed=[Rule.GENERAL_LIABILITY_IN_FORCE],
        still_open=[Rule.INSURED_NAME],
        new=[Rule.AUTO_LIABILITY],
    )
    assert changes_between(later, later).fixed == []
