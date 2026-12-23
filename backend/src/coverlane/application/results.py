"""What finished rules say about vendors: how each stands, and what a new certificate changed."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from uuid import UUID

import psycopg

from coverlane.application.checks import Check, vendor_checks
from coverlane.application.samples import Sample
from coverlane.domain.certificate import FieldName, FieldValue, value_from_text
from coverlane.domain.rules import Finding, Outcome, Rule
from coverlane.domain.standing import Changes, Standing, changes_between, standing_on


@dataclass(frozen=True)
class Result:
    """How a vendor stands today, from its newest check that has findings."""

    check_id: UUID
    as_of: date
    standing: Standing
    reasons: list[str]
    sample: Sample | None


@dataclass(frozen=True)
class ChangesSince:
    check: Check
    changes: Changes
    # If so, an issue can be gone without a better certificate.
    requirements_changed: bool


@dataclass(frozen=True)
class CheckInHistory:
    check: Check
    # None until the rules have run.
    issues: list[Finding] | None
    # None without an earlier check to compare with.
    changes: ChangesSince | None


def latest_results(
    connection: psycopg.Connection,
    organization_id: UUID,
    today: date,
    vendor_id: UUID | None = None,
    *,
    of_samples: bool | None = None,
) -> dict[UUID, Result]:
    """Return the newest result of each vendor that has one, or only of the given vendor.

    A newer check without findings is skipped, so it never hides issues that are already known.
    A sample counts only for a vendor without a result of an uploaded certificate. To get only the
    results of one kind, say which.
    """
    rows = connection.execute(
        """
        SELECT DISTINCT ON (certificate.vendor_id)
               certificate.vendor_id, run.id, run.as_of, confirmation.field_values,
               certificate.sample
        FROM app.check_runs AS run
        JOIN app.certificates AS certificate
          ON certificate.organization_id = run.organization_id
          AND certificate.id = run.certificate_id
        JOIN app.field_confirmations AS confirmation
          ON confirmation.organization_id = run.organization_id
          AND confirmation.check_run_id = run.id
        WHERE run.organization_id = %s
          AND certificate.vendor_id = COALESCE(%s, certificate.vendor_id)
          AND (certificate.sample IS NOT NULL) = COALESCE(%s, certificate.sample IS NOT NULL)
          AND EXISTS (
            SELECT FROM app.findings AS finding
            WHERE finding.organization_id = run.organization_id AND finding.check_run_id = run.id
          )
        ORDER BY certificate.vendor_id, certificate.sample IS NOT NULL, run.created_at DESC, run.id
        """,
        [organization_id, vendor_id, of_samples],
    ).fetchall()
    findings = _findings(connection, organization_id, [run_id for _, run_id, *_ in rows])
    results: dict[UUID, Result] = {}
    for checked_vendor_id, run_id, as_of, texts, sample in rows:
        standing, reasons = standing_on(today, findings[run_id], _values(texts), as_of=as_of)
        results[checked_vendor_id] = Result(run_id, as_of, standing, reasons, sample)
    return results


def vendor_history(
    connection: psycopg.Connection, organization_id: UUID, vendor_id: UUID
) -> list[CheckInHistory]:
    """Return the vendor's checks with their issues, newest first."""
    checks = vendor_checks(connection, organization_id, vendor_id)
    by_id = {check.id: check for check in checks}
    findings = _findings(connection, organization_id, by_id)
    history: list[CheckInHistory] = []
    for check in checks:
        found = findings.get(check.id)
        # An earlier check always belongs to the same vendor.
        earlier = by_id[check.previous_run_id] if check.previous_run_id else None
        changes = None
        if found and earlier and earlier.id in findings:
            changes = ChangesSince(
                earlier,
                changes_between(findings[earlier.id], found),
                requirements_changed=earlier.requirement_set_id != check.requirement_set_id,
            )
        issues = (
            [finding for finding in found if finding.outcome is Outcome.ISSUE] if found else None
        )
        history.append(CheckInHistory(check, issues, changes))
    return history


def _findings(
    connection: psycopg.Connection, organization_id: UUID, run_ids: Iterable[UUID]
) -> dict[UUID, list[Finding]]:
    """Return the findings of each run that has any, in the order of the rules."""
    rows = connection.execute(
        """
        SELECT check_run_id, rule, outcome, reason, fields FROM app.findings
        WHERE organization_id = %s AND check_run_id = ANY(%s)
        ORDER BY array_position(%s::text[], rule)
        """,
        [organization_id, list(run_ids), list(Rule)],
    ).fetchall()
    findings: defaultdict[UUID, list[Finding]] = defaultdict(list)
    for run_id, rule, outcome, reason, fields in rows:
        findings[run_id].append(
            Finding(Rule(rule), Outcome(outcome), reason, tuple(map(FieldName, fields)))
        )
    return dict(findings)


def _values(texts: dict[str, str | None]) -> dict[FieldName, FieldValue | None]:
    return {
        FieldName(name): None if text is None else value_from_text(FieldName(name), text)
        for name, text in texts.items()
    }
