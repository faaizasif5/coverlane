"""How vendors stand, and what a corrected certificate changed, through the API."""

from collections.abc import Iterator
from datetime import date
from typing import Any
from uuid import UUID

import psycopg
import pytest
from api_client import MemoryStorage, client_for, signed_in
from fastapi.testclient import TestClient
from httpx2 import Response
from runs import EXPIRED, IN_FORCE, add_run
from tenants import Tenant, create_tenant

from coverlane.domain.rules import Rule
from tests.auth_server import AuthServer

TODAY = date(2027, 2, 1)


@pytest.fixture
def headers(auth: AuthServer, tenant: Tenant) -> dict[str, str]:
    return signed_in(auth, tenant.user_id)


@pytest.fixture
def client(api_url: str, auth: AuthServer) -> Iterator[TestClient]:
    with client_for(api_url, auth.url, today=TODAY) as client:
        yield client


@pytest.fixture
def tenant(admin: psycopg.Connection) -> Tenant:
    """An organization whose only vendor has no checks."""
    tenant = create_tenant(admin, "Sample General Contractors Inc.")
    admin.execute("TRUNCATE app.check_runs CASCADE")
    return tenant


def add_check(
    admin: psycopg.Connection,
    tenant: Tenant,
    *issues: Rule,
    as_of: date = IN_FORCE,
    status: str = "completed",
    follows: UUID | None = None,
    has_result: bool = True,
) -> UUID:
    """Add a check that is newer than the others, with these rules as its issues."""
    run_id = add_run(admin, tenant, as_of=as_of, status=status, confirmed=has_result)
    admin.execute(
        "UPDATE app.check_runs SET previous_run_id = %s, created_at = clock_timestamp()"
        " WHERE id = %s",
        [follows, run_id],
    )
    if has_result:
        for rule in Rule:
            admin.execute(
                """
                INSERT INTO app.findings
                  (organization_id, check_run_id, rule, outcome, reason, fields)
                VALUES (%s, %s, %s, %s, %s, '{insured_name}')
                """,
                [
                    tenant.organization_id,
                    run_id,
                    rule,
                    "issue" if rule in issues else "pass",
                    f"About {rule}.",
                ],
            )
    return run_id


def listed_vendor(client: TestClient, headers: dict[str, str]) -> dict[str, Any]:
    [vendor] = client.get("/vendors", headers=headers).json()["vendors"]
    return vendor


def history(client: TestClient, headers: dict[str, str], tenant: Tenant) -> list[dict[str, Any]]:
    return client.get(f"/vendors/{tenant.vendor_id}", headers=headers).json()["checks"]


def test_a_vendor_without_a_result_has_no_standing(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    assert listed_vendor(client, headers)["latest_result"] is None

    add_check(admin, tenant, status="awaiting_confirmation", has_result=False)

    vendor = listed_vendor(client, headers)
    assert vendor["latest_result"] is None
    assert vendor["latest_check"]["status"] == "awaiting_confirmation"


def test_a_vendor_stands_as_its_newest_result(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    add_check(admin, tenant)
    newest = add_check(admin, tenant, Rule.INSURED_NAME, Rule.ADDITIONAL_INSURED)

    assert listed_vendor(client, headers)["latest_result"] == {
        "check_id": str(newest),
        "as_of": "2027-01-15",
        "standing": "issues_found",
        "reasons": ["About insured_name.", "About additional_insured."],
        "sample": None,
    }


@pytest.mark.parametrize("status", ["queued", "awaiting_confirmation", "failed"])
def test_a_new_certificate_without_a_result_does_not_hide_known_issues(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    status: str,
) -> None:
    known = add_check(admin, tenant, Rule.INSURED_NAME)
    newer = add_check(admin, tenant, status=status, has_result=False)

    vendor = listed_vendor(client, headers)

    assert vendor["latest_result"]["check_id"] == str(known)
    assert vendor["latest_result"]["standing"] == "issues_found"
    assert (vendor["latest_check"]["id"], vendor["latest_check"]["status"]) == (str(newer), status)


def test_a_result_counts_before_its_email_is_decided(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    add_check(admin, tenant)
    newer = add_check(admin, tenant, Rule.INSURED_NAME, status="awaiting_approval")

    result = listed_vendor(client, headers)["latest_result"]
    assert (result["check_id"], result["standing"]) == (str(newer), "issues_found")


@pytest.mark.parametrize(
    ("today", "standing", "reasons"),
    [
        (date(2027, 5, 30), "no_issues_found", []),
        (date(2027, 6, 1), "expiring_soon", ["General liability expires on 2027-06-30."]),
        (
            date(2027, 7, 1),
            "issues_found",
            ["General liability has expired since, on 2027-06-30."],
        ),
    ],
)
def test_standing_changes_as_time_passes(
    admin: psycopg.Connection,
    api_url: str,
    auth: AuthServer,
    headers: dict[str, str],
    tenant: Tenant,
    today: date,
    standing: str,
    reasons: list[str],
) -> None:
    add_check(admin, tenant)

    with client_for(api_url, auth.url, today=today) as client:
        result = listed_vendor(client, headers)["latest_result"]

    assert (result["standing"], result["reasons"]) == (standing, reasons)


def test_a_vendors_own_page_says_how_it_stands_today_too(
    admin: psycopg.Connection,
    api_url: str,
    auth: AuthServer,
    headers: dict[str, str],
    tenant: Tenant,
) -> None:
    add_check(admin, tenant)
    path = f"/vendors/{tenant.vendor_id}"

    with client_for(api_url, auth.url, today=date(2027, 7, 1)) as client:
        vendor = client.get(path, headers=headers).json()
        listed = listed_vendor(client, headers)

    # The check itself had no issues, so without this the page would contradict the dashboard.
    assert vendor["checks"][0]["issues"] == []
    assert vendor["latest_result"]["standing"] == "issues_found"
    assert vendor["latest_result"] == listed["latest_result"]


def test_history_shows_issues_and_what_a_corrected_certificate_changed(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    first = add_check(
        admin, tenant, Rule.GENERAL_LIABILITY_IN_FORCE, Rule.INSURED_NAME, as_of=EXPIRED
    )
    add_check(admin, tenant, Rule.INSURED_NAME, Rule.AUTO_LIABILITY, follows=first)
    add_check(admin, tenant, status="queued", follows=first, has_result=False)

    waiting, second, earliest = history(client, headers, tenant)

    assert (waiting["issues"], waiting["changes"]) == (None, None)
    assert second["issues"] == [
        {"rule": "auto_liability", "reason": "About auto_liability."},
        {"rule": "insured_name", "reason": "About insured_name."},
    ]
    assert second["changes"] == {
        "since_check_id": str(first),
        "since_as_of": EXPIRED.isoformat(),
        "requirements_changed": False,
        "fixed": ["general_liability_in_force"],
        "still_open": ["insured_name"],
        "new": ["auto_liability"],
    }
    assert [issue["rule"] for issue in earliest["issues"]] == [
        "general_liability_in_force",
        "insured_name",
    ]
    assert earliest["changes"] is None


def test_a_comparison_says_if_the_requirements_changed(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    """An issue can disappear because a limit was lowered, not because the vendor fixed it."""
    first = add_check(admin, tenant, Rule.AUTO_LIABILITY)
    lower = {
        "general_liability_each_occurrence": 1_000_000,
        "general_liability_aggregate": 2_000_000,
        "auto_liability": 500_000,
        "additional_insured": True,
        "based_on_version": 1,
    }
    assert client.put("/requirements", json=lower, headers=headers).status_code == 200
    second = add_check(admin, tenant, follows=first)
    admin.execute(
        """
        UPDATE app.check_runs SET requirement_set_id =
          (SELECT id FROM app.requirement_sets WHERE organization_id = %s AND version = 2)
        WHERE id = %s
        """,
        [tenant.organization_id, second],
    )

    latest, _ = history(client, headers, tenant)

    assert latest["changes"]["fixed"] == ["auto_liability"]
    assert latest["changes"]["requirements_changed"] is True


def test_a_check_without_issues_has_an_empty_list(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    add_check(admin, tenant)

    [check] = history(client, headers, tenant)
    assert check["issues"] == []


def test_another_organizations_results_are_not_mixed_in(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    add_check(admin, tenant)
    theirs = create_tenant(admin, "Theirs")
    add_check(admin, theirs, Rule.INSURED_NAME)

    assert listed_vendor(client, headers)["latest_result"]["standing"] == "no_issues_found"
    assert len(history(client, headers, tenant)) == 1


def make_sample(admin: psycopg.Connection, tenant: Tenant, run_id: UUID) -> None:
    """Let the run check a sample instead of an uploaded file."""
    admin.execute(
        """
        WITH certificate AS (
          INSERT INTO app.certificates (organization_id, vendor_id, sample, sha256)
          VALUES (%s, %s, 'expired', repeat('a', 64)) RETURNING id
        )
        UPDATE app.check_runs SET certificate_id = certificate.id FROM certificate
        WHERE check_runs.id = %s
        """,
        [tenant.organization_id, tenant.vendor_id, run_id],
    )


def test_a_sample_never_hides_the_result_of_an_upload(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    upload = add_check(admin, tenant, Rule.GENERAL_LIABILITY_IN_FORCE)
    make_sample(admin, tenant, add_check(admin, tenant))

    vendor = listed_vendor(client, headers)

    assert vendor["latest_result"]["check_id"] == str(upload)
    assert vendor["latest_result"]["sample"] is None
    assert vendor["latest_check"]["id"] == str(upload)


def test_a_result_says_that_it_comes_from_a_sample(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str], tenant: Tenant
) -> None:
    run_id = add_check(admin, tenant)
    make_sample(admin, tenant, run_id)

    result = listed_vendor(client, headers)["latest_result"]

    assert (result["check_id"], result["sample"]) == (str(run_id), "expired")


def test_uploads_and_samples_are_not_compared_with_each_other(
    admin: psycopg.Connection,
    api_url: str,
    auth: AuthServer,
    headers: dict[str, str],
    tenant: Tenant,
) -> None:
    upload = add_check(admin, tenant)
    sample = add_check(admin, tenant)
    make_sample(admin, tenant, sample)

    with client_for(api_url, auth.url, MemoryStorage(), today=TODAY) as client:
        uploaded = client.post(
            f"/vendors/{tenant.vendor_id}/certificates?as_of=2027-02-01",
            content=b"%PDF-1.7",
            headers=headers | {"Content-Type": "application/pdf"},
        )
        sampled = client.post(
            f"/vendors/{tenant.vendor_id}/samples",
            json={"sample": "corrected"},
            # Only a demo has samples.
            headers={"Authorization": f"Bearer {auth.token(tenant.user_id, is_anonymous=True)}"},
        )

    def followed_by(response: Response) -> object:
        query = "SELECT previous_run_id FROM app.check_runs WHERE id = %s"
        row = admin.execute(query, [response.json()["id"]]).fetchone()
        assert row is not None
        return row[0]

    assert (followed_by(uploaded), followed_by(sampled)) == (upload, sample)
