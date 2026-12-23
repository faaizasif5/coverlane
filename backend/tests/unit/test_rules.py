from collections.abc import Mapping
from datetime import date

import pytest

from coverlane.domain.certificate import FieldName, FieldValue
from coverlane.domain.rules import (
    Expected,
    Finding,
    Outcome,
    Requirements,
    Rule,
    check_certificate,
)

EFFECTIVE = date(2026, 7, 1)
EXPIRES = date(2027, 6, 30)
IN_FORCE = date(2027, 1, 15)

REQUIREMENTS = Requirements(
    general_liability_each_occurrence=1_000_000,
    general_liability_aggregate=2_000_000,
    auto_liability=750_000,
    additional_insured=True,
)
EXPECTED = Expected(
    vendor_name="Example Roofing LLC",
    organization_name="Example Construction Inc.",
    requirements=REQUIREMENTS,
)
# Exactly the minimum limits, so the edge itself is covered.
COMPLETE: dict[FieldName, FieldValue | None] = dict.fromkeys(FieldName) | {
    FieldName.INSURED_NAME: "EXAMPLE ROOFING, L.L.C.",
    FieldName.CERTIFICATE_HOLDER: "Example Construction Incorporated",
    FieldName.GENERAL_LIABILITY_EFFECTIVE_DATE: EFFECTIVE,
    FieldName.GENERAL_LIABILITY_EXPIRY_DATE: EXPIRES,
    FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT: 1_000_000,
    FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT: 2_000_000,
    FieldName.AUTO_LIABILITY_EFFECTIVE_DATE: EFFECTIVE,
    FieldName.AUTO_LIABILITY_EXPIRY_DATE: EXPIRES,
    FieldName.AUTO_LIABILITY_LIMIT: 750_000,
    FieldName.WORKERS_COMPENSATION_EFFECTIVE_DATE: EFFECTIVE,
    FieldName.WORKERS_COMPENSATION_EXPIRY_DATE: EXPIRES,
    FieldName.ADDITIONAL_INSURED: True,
}

IN_FORCE_RULES = [
    pytest.param(
        Rule.GENERAL_LIABILITY_IN_FORCE, "general_liability", "general liability", id="general"
    ),
    pytest.param(
        Rule.WORKERS_COMPENSATION_IN_FORCE,
        "workers_compensation",
        "workers' compensation",
        id="workers",
    ),
    pytest.param(Rule.AUTO_LIABILITY, "auto_liability", "auto liability", id="auto"),
]


def check(
    rule: Rule,
    changes: Mapping[FieldName, FieldValue | None] | None = None,
    *,
    as_of: date = IN_FORCE,
    expected: Expected = EXPECTED,
) -> Finding:
    """Change a complete certificate, and return what one rule finds."""
    findings = check_certificate(COMPLETE | dict(changes or {}), expected, as_of)
    return next(finding for finding in findings if finding.rule is rule)


def test_a_complete_certificate_passes_every_rule_in_order() -> None:
    findings = check_certificate(COMPLETE, EXPECTED, IN_FORCE)

    assert [finding.rule for finding in findings] == list(Rule)
    assert {finding.outcome for finding in findings} == {Outcome.PASS}
    assert all(finding.reason and finding.fields for finding in findings)


def test_an_empty_certificate_breaks_every_rule() -> None:
    findings = check_certificate(dict.fromkeys(FieldName), EXPECTED, IN_FORCE)

    assert [finding.rule for finding in findings] == list(Rule)
    assert {finding.outcome for finding in findings} == {Outcome.ISSUE}


@pytest.mark.parametrize("rule", list(Rule))
def test_a_rule_fails_if_any_field_it_uses_is_missing(rule: Rule) -> None:
    for name in check(rule).fields:
        assert check(rule, {name: None}).outcome is Outcome.ISSUE, name


@pytest.mark.parametrize("rule", list(Rule))
def test_a_rule_names_every_field_it_uses(rule: Rule) -> None:
    others = {name: None for name in FieldName if name not in check(rule).fields}

    assert check(rule, others) == check(rule)


@pytest.mark.parametrize(("rule", "policy", "label"), IN_FORCE_RULES)
class TestInForce:
    @pytest.mark.parametrize("as_of", [EFFECTIVE, IN_FORCE, EXPIRES])
    def test_from_the_first_day_to_the_last(
        self, rule: Rule, policy: str, label: str, as_of: date
    ) -> None:
        assert check(rule, as_of=as_of).outcome is Outcome.PASS

    def test_not_the_day_before(self, rule: Rule, policy: str, label: str) -> None:
        finding = check(rule, as_of=date(2026, 6, 30))

        assert finding.outcome is Outcome.ISSUE
        assert finding.reason == f"{label.capitalize()} does not start until 2026-07-01."

    def test_not_the_day_after(self, rule: Rule, policy: str, label: str) -> None:
        finding = check(rule, as_of=date(2027, 7, 1))

        assert finding.outcome is Outcome.ISSUE
        assert finding.reason == f"{label.capitalize()} expired on 2027-06-30."

    @pytest.mark.parametrize("missing", ["effective", "expiry"])
    def test_not_without_both_dates(
        self, rule: Rule, policy: str, label: str, missing: str
    ) -> None:
        finding = check(rule, {FieldName(f"{policy}_{missing}_date"): None})

        assert finding.outcome is Outcome.ISSUE
        assert finding.reason == f"The {label} {missing} date is missing."

    def test_not_if_the_policy_is_not_listed(self, rule: Rule, policy: str, label: str) -> None:
        nothing = {name: None for name in FieldName if name.startswith(policy)}

        finding = check(rule, nothing)

        assert finding.outcome is Outcome.ISSUE
        assert finding.reason == f"No {label} policy is listed."


@pytest.mark.parametrize(
    ("rule", "field", "minimum"),
    [
        (
            Rule.GENERAL_LIABILITY_EACH_OCCURRENCE,
            FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT,
            1_000_000,
        ),
        (
            Rule.GENERAL_LIABILITY_AGGREGATE,
            FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT,
            2_000_000,
        ),
        (Rule.AUTO_LIABILITY, FieldName.AUTO_LIABILITY_LIMIT, 750_000),
    ],
)
def test_a_limit_must_reach_its_minimum(rule: Rule, field: FieldName, minimum: int) -> None:
    assert check(rule, {field: minimum + 1}).outcome is Outcome.PASS
    assert check(rule, {field: minimum}).outcome is Outcome.PASS
    assert check(rule, {field: 0}).outcome is Outcome.ISSUE
    below = check(rule, {field: minimum - 1})
    assert below.outcome is Outcome.ISSUE
    assert f"${minimum - 1:,}, below the ${minimum:,} minimum" in below.reason


def test_an_umbrella_does_not_count_toward_another_limit() -> None:
    low = {
        FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT: 500_000,
        FieldName.UMBRELLA_EFFECTIVE_DATE: EFFECTIVE,
        FieldName.UMBRELLA_EXPIRY_DATE: EXPIRES,
        FieldName.UMBRELLA_LIMIT: 5_000_000,
    }

    finding = check(Rule.GENERAL_LIABILITY_EACH_OCCURRENCE, low)

    assert finding.outcome is Outcome.ISSUE
    assert finding.reason == (
        "General liability per occurrence is $500,000, below the $1,000,000 minimum."
    )


def test_a_pass_reports_what_the_certificate_says_not_that_a_vendor_is_covered() -> None:
    reasons = {
        finding.rule: finding.reason for finding in check_certificate(COMPLETE, EXPECTED, IN_FORCE)
    }

    assert reasons[Rule.ADDITIONAL_INSURED] == (
        "The certificate says the holder is an additional insured."
    )
    assert reasons[Rule.GENERAL_LIABILITY_IN_FORCE] == (
        "The certificate shows general liability in force until 2027-06-30."
    )
    assert reasons[Rule.AUTO_LIABILITY] == (
        "The certificate shows auto liability in force until 2027-06-30, "
        "with a limit that meets the $750,000 minimum."
    )


def test_auto_liability_reports_every_problem() -> None:
    finding = check(
        Rule.AUTO_LIABILITY, {FieldName.AUTO_LIABILITY_LIMIT: 500_000}, as_of=date(2027, 7, 1)
    )

    assert finding.reason == (
        "Auto liability expired on 2027-06-30. "
        "Auto liability is $500,000, below the $750,000 minimum."
    )


@pytest.mark.parametrize(
    ("rule", "field", "reason"),
    [
        (
            Rule.INSURED_NAME,
            FieldName.INSURED_NAME,
            'The insured is "Another Company", not "Example Roofing LLC".',
        ),
        (
            Rule.CERTIFICATE_HOLDER,
            FieldName.CERTIFICATE_HOLDER,
            'The certificate holder is "Another Company", not "Example Construction Inc.".',
        ),
    ],
)
def test_a_different_name_is_an_issue(rule: Rule, field: FieldName, reason: str) -> None:
    finding = check(rule, {field: "Another Company"})

    assert finding.outcome is Outcome.ISSUE
    assert finding.reason == reason


@pytest.mark.parametrize(
    ("answer", "required", "outcome"),
    [
        (True, True, Outcome.PASS),
        (False, True, Outcome.ISSUE),
        (None, True, Outcome.ISSUE),
        (True, False, Outcome.PASS),
        (False, False, Outcome.PASS),
        (None, False, Outcome.PASS),
    ],
)
def test_additional_insured_matters_only_if_required(
    answer: bool | None, required: bool, outcome: Outcome
) -> None:
    requirements = Requirements(0, 0, 0, additional_insured=required)
    expected = Expected("Example Roofing LLC", "Example Construction Inc.", requirements)

    finding = check(
        Rule.ADDITIONAL_INSURED, {FieldName.ADDITIONAL_INSURED: answer}, expected=expected
    )

    assert finding.outcome is outcome


def test_a_missing_limit_fails_even_if_the_minimum_is_zero() -> None:
    expected = Expected("", "", Requirements(0, 0, 0, additional_insured=False))
    missing = {FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT: None}

    finding = check(Rule.GENERAL_LIABILITY_AGGREGATE, missing, expected=expected)

    assert finding.outcome is Outcome.ISSUE
