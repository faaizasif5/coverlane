from collections.abc import Callable
from datetime import date, timedelta
from uuid import UUID

import psycopg
import pytest
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from runs import EXPIRED, IN_FORCE, add_job, add_run, drafts, events, outcomes, read
from tenants import Tenant

from coverlane.application.drafts import Writer, save_draft, undrafted_brief
from coverlane.application.email_writer import Email
from coverlane.application.evaluation import evaluate_certificate
from coverlane.application.jobs import ClaimedJob, LeaseLostError, claim_job
from coverlane.domain.certificate import FieldName
from coverlane.domain.rules import Rule
from coverlane.infrastructure.database import organization_transaction


def add_queued_run(admin: psycopg.Connection, tenant: Tenant, as_of: date) -> UUID:
    run_id = add_run(admin, tenant, as_of=as_of)
    add_job(admin, tenant, run_id)
    return run_id


def claim(pool: ConnectionPool) -> ClaimedJob:
    with pool.connection() as connection:
        job = claim_job(connection, "worker", timedelta(minutes=1))
    assert job is not None
    return job


@pytest.mark.parametrize(
    ("as_of", "expected"),
    [(IN_FORCE, ["pass"] * 8), (EXPIRED, ["issue"] + ["pass"] * 7)],
)
def test_evaluating_twice_saves_each_finding_once(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    tenant: Tenant,
    as_of: date,
    expected: list[str],
) -> None:
    run_id = add_queued_run(admin, tenant, as_of)
    job = claim(worker_pool)

    for _ in range(2):
        with organization_transaction(worker_pool, job.organization_id) as connection:
            assert evaluate_certificate(connection, job) is ("issue" in expected)

    assert outcomes(admin, run_id) == expected
    assert events(admin, run_id) == ["certificate_evaluated"]


def test_repeating_an_evaluation_returns_the_saved_result(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    """A new release can change a rule between two attempts at the same run."""
    run_id = add_queued_run(admin, tenant, IN_FORCE)
    admin.execute(
        """
        INSERT INTO app.findings (organization_id, check_run_id, rule, outcome, reason, fields)
        VALUES (%s, %s, 'general_liability_in_force', 'issue', 'Saved by the old release',
                '{general_liability_expiry_date}')
        """,
        [tenant.organization_id, run_id],
    )
    job = claim(worker_pool)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        assert evaluate_certificate(connection, job) is True

    # The rules that the old release did not have are still applied.
    assert outcomes(admin, run_id) == ["issue"] + ["pass"] * 7


def test_each_finding_names_the_fields_it_used(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    run_id = add_queued_run(admin, tenant, IN_FORCE)
    job = claim(worker_pool)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        evaluate_certificate(connection, job)

    fields = admin.execute(
        "SELECT rule, fields FROM app.findings WHERE check_run_id = %s", [run_id]
    ).fetchall()
    assert {rule for rule, _ in fields} == set(Rule)
    assert dict(fields)[Rule.AUTO_LIABILITY] == [
        "auto_liability_effective_date",
        "auto_liability_expiry_date",
        "auto_liability_limit",
    ]


def test_a_check_uses_the_requirements_stored_for_it(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    run_id = add_queued_run(admin, tenant, IN_FORCE)
    # Every value differs from the others and from the defaults, so none can be mixed up.
    admin.execute(
        """
        WITH stored AS (
          INSERT INTO app.requirement_sets
            (organization_id, version, general_liability_each_occurrence,
             general_liability_aggregate, auto_liability, additional_insured)
          VALUES (%s, 2, 3000000, 4000000, 5000000, false) RETURNING id
        )
        UPDATE app.check_runs SET requirement_set_id = stored.id FROM stored
        WHERE check_runs.id = %s
        """,
        [tenant.organization_id, run_id],
    )
    admin.execute(
        """
        UPDATE app.field_confirmations
        SET field_values = field_values || '{"additional_insured": "no"}'
        WHERE check_run_id = %s
        """,
        [run_id],
    )
    job = claim(worker_pool)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        evaluate_certificate(connection, job)

    issues = admin.execute(
        "SELECT rule, reason FROM app.findings WHERE check_run_id = %s AND outcome = 'issue'",
        [run_id],
    ).fetchall()
    assert dict(issues) == {
        "general_liability_each_occurrence": (
            "General liability per occurrence is $1,000,000, below the $3,000,000 minimum."
        ),
        "general_liability_aggregate": (
            "General liability aggregate is $2,000,000, below the $4,000,000 minimum."
        ),
        "auto_liability": "Auto liability is $1,000,000, below the $5,000,000 minimum.",
    }


def test_new_requirements_do_not_change_a_check_that_has_started(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    run_id = add_queued_run(admin, tenant, IN_FORCE)
    admin.execute(
        """
        INSERT INTO app.requirement_sets
          (organization_id, version, general_liability_each_occurrence, general_liability_aggregate,
           auto_liability, additional_insured)
        VALUES (%s, 2, 9000000, 9000000, 9000000, true)
        """,
        [tenant.organization_id],
    )
    job = claim(worker_pool)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        assert evaluate_certificate(connection, job) is False

    assert outcomes(admin, run_id) == ["pass"] * 8


def test_the_brief_lists_every_issue_in_the_order_of_the_rules(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    run_id = add_queued_run(admin, tenant, IN_FORCE)
    changes = {
        FieldName.INSURED_NAME: "Another Company",
        FieldName.CERTIFICATE_HOLDER: None,
        FieldName.GENERAL_LIABILITY_EXPIRY_DATE: "2026-12-31",
        FieldName.GENERAL_LIABILITY_EACH_OCCURRENCE_LIMIT: "500000",
        FieldName.GENERAL_LIABILITY_AGGREGATE_LIMIT: None,
        FieldName.AUTO_LIABILITY_LIMIT: "999999",
        FieldName.WORKERS_COMPENSATION_EFFECTIVE_DATE: None,
        FieldName.WORKERS_COMPENSATION_EXPIRY_DATE: None,
        FieldName.ADDITIONAL_INSURED: "no",
    }
    admin.execute(
        """
        UPDATE app.field_confirmations SET field_values = field_values || %s
        WHERE check_run_id = %s
        """,
        [Jsonb(changes), run_id],
    )
    job = claim(worker_pool)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        assert evaluate_certificate(connection, job) is True
        brief = undrafted_brief(connection, job)

    assert brief is not None
    assert brief.vendor_name == "Northwind Example Roofing LLC"
    assert brief.organization_name == "Sample General Contractors Inc."
    assert list(brief.issues) == [
        "General liability expired on 2026-12-31.",
        "General liability per occurrence is $500,000, below the $1,000,000 minimum.",
        "The limit for general liability aggregate is not stated.",
        "No workers' compensation policy is listed.",
        "Auto liability is $999,999, below the $1,000,000 minimum.",
        'The insured is "Another Company", not "Northwind Example Roofing LLC".',
        'The certificate holder is not stated. It should be "Sample General Contractors Inc.".',
        "The certificate says the holder is not an additional insured.",
    ]


def test_only_the_first_draft_is_saved(
    admin: psycopg.Connection, worker_pool: ConnectionPool, tenant: Tenant
) -> None:
    run_id = add_queued_run(admin, tenant, EXPIRED)
    job = claim(worker_pool)
    with organization_transaction(worker_pool, job.organization_id) as connection:
        evaluate_certificate(connection, job)

    for text in ("First", "Second"):
        with organization_transaction(worker_pool, job.organization_id) as connection:
            save_draft(connection, job, Email("Subject", text), Writer.LLM)

    with organization_transaction(worker_pool, job.organization_id) as connection:
        assert undrafted_brief(connection, job) is None
    saved = admin.execute(
        "SELECT version, body, written_by FROM app.email_drafts WHERE check_run_id = %s", [run_id]
    ).fetchall()
    assert saved == [(1, "First", "llm")]
    assert read(
        admin, "SELECT recipient FROM app.email_drafts WHERE check_run_id = %s", run_id
    ) == ["office@example.com"]
    assert events(admin, run_id) == ["certificate_evaluated", "email_drafted"]


def save_any_draft(connection: psycopg.Connection, job: ClaimedJob) -> None:
    save_draft(connection, job, Email("Subject", "Body"), Writer.LLM)


@pytest.mark.parametrize("step", [evaluate_certificate, undrafted_brief, save_any_draft])
def test_a_worker_that_lost_its_job_saves_nothing(
    admin: psycopg.Connection,
    worker_pool: ConnectionPool,
    tenant: Tenant,
    step: Callable[[psycopg.Connection, ClaimedJob], object],
) -> None:
    run_id = add_queued_run(admin, tenant, EXPIRED)
    job = claim(worker_pool)
    admin.execute("UPDATE app.jobs SET lease_token = gen_random_uuid() WHERE id = %s", [job.id])

    with (
        pytest.raises(LeaseLostError),
        organization_transaction(worker_pool, job.organization_id) as connection,
    ):
        step(connection, job)

    assert outcomes(admin, run_id) == drafts(admin, run_id) == events(admin, run_id) == []
