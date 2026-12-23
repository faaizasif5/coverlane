"""Rules decide with code, never with an LLM. They use only values a person confirmed."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from coverlane.domain.certificate import FieldName, FieldValue
from coverlane.domain.names import is_same_company

type Fields = Mapping[FieldName, FieldValue | None]


class Rule(StrEnum):
    """In the order a person reads them."""

    GENERAL_LIABILITY_IN_FORCE = "general_liability_in_force"
    GENERAL_LIABILITY_EACH_OCCURRENCE = "general_liability_each_occurrence"
    GENERAL_LIABILITY_AGGREGATE = "general_liability_aggregate"
    WORKERS_COMPENSATION_IN_FORCE = "workers_compensation_in_force"
    AUTO_LIABILITY = "auto_liability"
    INSURED_NAME = "insured_name"
    CERTIFICATE_HOLDER = "certificate_holder"
    ADDITIONAL_INSURED = "additional_insured"


class Outcome(StrEnum):
    PASS = "pass"  # noqa: S105 - not a password
    ISSUE = "issue"


@dataclass(frozen=True)
class Requirements:
    """What an organization asks of its vendors. Limits are minimums in dollars."""

    general_liability_each_occurrence: int
    general_liability_aggregate: int
    auto_liability: int
    additional_insured: bool


@dataclass(frozen=True)
class Expected:
    """What a certificate is compared with."""

    vendor_name: str
    organization_name: str
    requirements: Requirements


@dataclass(frozen=True)
class Finding:
    rule: Rule
    outcome: Outcome
    reason: str
    # What the rule looked at. Their extracted fields lead to the evidence.
    fields: tuple[FieldName, ...]


@dataclass(frozen=True)
class Policy:
    label: str
    prefix: str

    @property
    def expiry_date(self) -> FieldName:
        return FieldName(f"{self.prefix}_expiry_date")

    @property
    def dates(self) -> tuple[FieldName, FieldName]:
        return FieldName(f"{self.prefix}_effective_date"), self.expiry_date

    def is_listed(self, fields: Fields) -> bool:
        return any(
            value is not None
            for name, value in fields.items()
            if name.startswith(f"{self.prefix}_")
        )


_GENERAL_LIABILITY = Policy("general liability", "general_liability")
_WORKERS_COMPENSATION = Policy("workers' compensation", "workers_compensation")
_AUTO_LIABILITY = Policy("auto liability", "auto_liability")
REQUIRED_POLICIES = (_GENERAL_LIABILITY, _WORKERS_COMPENSATION, _AUTO_LIABILITY)


def check_certificate(fields: Fields, expected: Expected, as_of: date) -> list[Finding]:
    """Apply every rule, in order."""
    requirements = expected.requirements
    return [
        _in_force(Rule.GENERAL_LIABILITY_IN_FORCE, _GENERAL_LIABILITY, fields, as_of),
        _limit(
            Rule.GENERAL_LIABILITY_EACH_OCCURRENCE,
            "General liability per occurrence",
            fields,
            FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT,
            requirements.general_liability_each_occurrence,
        ),
        _limit(
            Rule.GENERAL_LIABILITY_AGGREGATE,
            "General liability aggregate",
            fields,
            FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT,
            requirements.general_liability_aggregate,
        ),
        _in_force(Rule.WORKERS_COMPENSATION_IN_FORCE, _WORKERS_COMPENSATION, fields, as_of),
        _auto_liability(fields, requirements.auto_liability, as_of),
        _name(
            Rule.INSURED_NAME,
            "The insured",
            fields,
            FieldName.INSURED_NAME,
            expected.vendor_name,
        ),
        _name(
            Rule.CERTIFICATE_HOLDER,
            "The certificate holder",
            fields,
            FieldName.CERTIFICATE_HOLDER,
            expected.organization_name,
        ),
        _additional_insured(fields, is_required=requirements.additional_insured),
    ]


def _in_force(rule: Rule, policy: Policy, fields: Fields, as_of: date) -> Finding:
    problem = _date_problem(policy, fields, as_of)
    passed = f"The certificate shows {policy.label} in force until {fields[policy.dates[1]]}."
    return _finding(rule, problem, passed, policy.dates)


def _auto_liability(fields: Fields, minimum: int, as_of: date) -> Finding:
    policy, limit = _AUTO_LIABILITY, FieldName.AUTO_LIABILITY_LIMIT
    problems = [_date_problem(policy, fields, as_of)]
    if policy.is_listed(fields):
        problems.append(_limit_problem("Auto liability", fields[limit], minimum))
    passed = (
        f"The certificate shows auto liability in force until {fields[policy.dates[1]]}, "
        f"with a limit that meets the ${minimum:,} minimum."
    )
    problem = " ".join(problem for problem in problems if problem)
    return _finding(Rule.AUTO_LIABILITY, problem, passed, (*policy.dates, limit))


def _limit(rule: Rule, label: str, fields: Fields, field: FieldName, minimum: int) -> Finding:
    problem = _limit_problem(label, fields[field], minimum)
    return _finding(rule, problem, f"{label} meets the ${minimum:,} minimum.", (field,))


def _name(rule: Rule, label: str, fields: Fields, field: FieldName, expected: str) -> Finding:
    name = fields[field]
    problem = None
    if name is None:
        problem = f'{label} is not stated. It should be "{expected}".'
    elif not is_same_company(str(name), expected):
        problem = f'{label} is "{name}", not "{expected}".'
    return _finding(rule, problem, f'{label} is "{name}", as expected.', (field,))


def _additional_insured(fields: Fields, *, is_required: bool) -> Finding:
    field = FieldName.ADDITIONAL_INSURED
    answer = fields[field]
    problem = None
    if is_required and answer is None:
        problem = "The certificate does not say whether the holder is an additional insured."
    elif is_required and not answer:
        problem = "The certificate says the holder is not an additional insured."
    passed = (
        "The certificate says the holder is an additional insured."
        if answer
        else "The holder does not have to be an additional insured."
    )
    return _finding(Rule.ADDITIONAL_INSURED, problem, passed, (field,))


def _date_problem(policy: Policy, fields: Fields, as_of: date) -> str | None:
    label = policy.label
    effective, expires = (fields[name] for name in policy.dates)
    if not policy.is_listed(fields):
        return f"No {label} policy is listed."
    if effective is None and expires is None:
        return f"The {label} dates are missing."
    if not isinstance(effective, date):
        return f"The {label} effective date is missing."
    if not isinstance(expires, date):
        return f"The {label} expiry date is missing."
    if as_of < effective:
        return f"{label.capitalize()} does not start until {effective}."
    if as_of > expires:
        return f"{label.capitalize()} expired on {expires}."
    return None


def _limit_problem(label: str, limit: FieldValue | None, minimum: int) -> str | None:
    if not isinstance(limit, int):
        return f"The limit for {label[0].lower()}{label[1:]} is not stated."
    if limit < minimum:
        return f"{label} is ${limit:,}, below the ${minimum:,} minimum."
    return None


def _finding(
    rule: Rule, problem: str | None, passed: str, fields: tuple[FieldName, ...]
) -> Finding:
    if problem:
        return Finding(rule, Outcome.ISSUE, problem, fields)
    return Finding(rule, Outcome.PASS, passed, fields)
