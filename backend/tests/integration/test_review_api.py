"""Everything a person does with one check, through the API."""

import hashlib
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from api_client import client_for, signed_in
from fastapi.testclient import TestClient
from folder_storage import FolderStorage
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
from recorded import CERTIFICATES, VENDOR, run_check
from runs import (
    EXPIRED,
    IN_FORCE,
    add_decision,
    add_draft,
    add_event,
    add_job,
    add_run,
    decisions,
    drafts,
    events,
    inbox,
    job_statuses,
    read,
    run_status,
)
from tenants import Tenant, create_tenant, make_demo

from coverlane.application.storage import FileError, FileProblem
from coverlane.domain.certificate import FieldName
from coverlane.domain.rules import Rule
from coverlane.worker.runner import Worker
from tests.auth_server import AuthServer

CERTIFICATE = "complete_table.pdf"
EXPIRY = "general_liability_expiry_date"
UMBRELLA_LIMIT = "umbrella_limit"


@pytest.fixture
def headers(auth: AuthServer, tenant: Tenant) -> dict[str, str]:
    return signed_in(auth, tenant.user_id)


@pytest.fixture
def client(api_url: str, auth: AuthServer) -> Iterator[TestClient]:
    with client_for(api_url, auth.url, FolderStorage(CERTIFICATES)) as client:
        yield client


@pytest.fixture
def worker(worker_pool: ConnectionPool) -> Worker:
    return Worker(worker_pool, run_check)


@pytest.fixture
def run_id(admin: psycopg.Connection, tenant: Tenant) -> UUID:
    """A run whose certificate nobody has read yet."""
    use_certificate(admin, tenant, CERTIFICATE)
    run_id = add_run(admin, tenant, as_of=IN_FORCE, confirmed=False)
    add_job(admin, tenant, run_id)
    return run_id


def use_certificate(admin: psycopg.Connection, tenant: Tenant, name: str) -> None:
    sha256 = hashlib.sha256((CERTIFICATES / CERTIFICATE).read_bytes()).hexdigest()
    admin.execute(
        "UPDATE app.certificates SET storage_path = %s, sha256 = %s WHERE id = %s",
        [name, sha256, tenant.certificate_id],
    )


@pytest.fixture
def awaiting_approval(admin: psycopg.Connection, tenant: Tenant) -> tuple[UUID, UUID]:
    """A run that is waiting for a decision, and its draft."""
    run_id = add_run(admin, tenant, as_of=EXPIRED, status="awaiting_approval")
    return run_id, add_draft(admin, tenant, run_id)


def review(client: TestClient, headers: dict[str, str], run_id: UUID) -> dict[str, Any]:
    response = client.get(f"/checks/{run_id}", headers=headers)
    assert response.status_code == 200
    return response.json()


def as_extracted(admin: psycopg.Connection, run_id: UUID) -> dict[str, Any]:
    """A confirmation that changes nothing."""
    values = dict(
        admin.execute(
            "SELECT name, value FROM app.extracted_fields WHERE check_run_id = %s", [run_id]
        ).fetchall()
    )
    return confirmation(values)


def confirmation(values: dict[str, str | None]) -> dict[str, Any]:
    return {
        "values": values,
        "not_on_certificate": [name for name, value in values.items() if value is None],
    }


def approval(draft_id: UUID, **changes: str) -> dict[str, str]:
    """An approval of the draft that add_draft makes."""
    return {
        "decision": "approved",
        "email_draft_id": str(draft_id),
        "recipient": "office@example.com",
        "subject": "Subject",
        "body": "Body",
        **changes,
    }


def test_a_check_goes_from_upload_to_sent_email(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    worker: Worker,
    run_id: UUID,
) -> None:
    make_demo(admin, tenant)
    before = review(client, headers, run_id)
    assert (before["status"], before["fields"], before["findings"]) == ("queued", [], [])
    assert (before["vendor"], before["email"]) == (
        {"id": str(tenant.vendor_id), "name": VENDOR},
        None,
    )

    worker.run_next_job()
    to_confirm = review(client, headers, run_id)
    assert to_confirm["status"] == "awaiting_confirmation"
    assert to_confirm["confirmed_at"] is None
    fields = to_confirm["fields"]
    assert [field["name"] for field in fields] == list(FieldName)
    expiry = next(field for field in fields if field["name"] == EXPIRY)
    assert (expiry["status"], expiry["value"], expiry["confirmed_value"]) == (
        "found",
        "2027-06-30",
        None,
    )
    assert (expiry["evidence"]["quote"], expiry["evidence"]["page"]) == ("06/30/2027", 1)
    assert set(expiry["evidence"]["box"]) == {"left", "top", "right", "bottom"}

    values = as_extracted(admin, run_id)["values"]
    response = client.post(
        f"/checks/{run_id}/confirmation",
        headers=headers,
        json=confirmation({**values, EXPIRY: "2026-12-31"}),
    )
    assert response.status_code == 204
    worker.run_next_job()

    to_approve = review(client, headers, run_id)
    assert (to_approve["status"], to_approve["confirmed_at"] is None) == (
        "awaiting_approval",
        False,
    )
    fields = to_approve["fields"]
    expiry = next(field for field in fields if field["name"] == EXPIRY)
    assert (expiry["value"], expiry["confirmed_value"]) == ("2027-06-30", "2026-12-31")
    findings = to_approve["findings"]
    assert [finding["rule"] for finding in findings] == list(Rule)
    assert findings[0] == {
        "rule": "general_liability_in_force",
        "outcome": "issue",
        "reason": "General liability expired on 2026-12-31.",
        "fields": ["general_liability_effective_date", EXPIRY],
    }
    email = to_approve["email"]
    assert (email["written_by"], email["decision"], email["sent_at"]) == ("llm", None, None)

    response = client.post(
        f"/checks/{run_id}/decision",
        headers=headers,
        json={
            "decision": "approved",
            "email_draft_id": email["id"],
            "recipient": "new.address@example.com",
            "subject": "Please renew",
            # As a browser sends line breaks.
            "body": "Hello,\r\n\r\nplease renew by hand.",
        },
    )
    assert response.status_code == 204
    worker.run_next_job()

    finished = review(client, headers, run_id)
    assert finished["status"] == "completed"
    email = finished["email"]
    assert (email["written_by"], email["decision"]) == ("person", "approved")
    assert email["body"] == "Hello,\n\nplease renew by hand."
    assert email["decided_at"] is not None
    assert email["sent_at"] is not None
    assert admin.execute(
        "SELECT recipient, subject, body FROM app.inbox_messages WHERE organization_id = %s"
        " AND subject <> 'Example subject'",
        [tenant.organization_id],
    ).fetchall() == [("new.address@example.com", "Please renew", "Hello,\n\nplease renew by hand.")]
    person = str(tenant.user_id)
    assert admin.execute(
        """
        SELECT actor, action FROM app.audit_events
        WHERE check_run_id = %s AND actor <> 'system' ORDER BY created_at
        """,
        [run_id],
    ).fetchall() == [
        (person, "fields_corrected"),
        (person, "email_edited"),
        (person, "email_approved"),
    ]


def test_the_review_says_if_the_certificate_was_read_without_its_picture(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    run_id: UUID,
) -> None:
    path = f"/checks/{run_id}"
    assert client.get(path, headers=headers).json()["read_without_picture"] is False

    add_event(admin, tenant, run_id, "read_without_picture")

    assert client.get(path, headers=headers).json()["read_without_picture"] is True


def test_the_certificate_can_be_opened(
    client: TestClient, headers: dict[str, str], run_id: UUID
) -> None:
    response = client.get(f"/checks/{run_id}/certificate", headers=headers)

    assert response.status_code == 200
    assert response.content == (CERTIFICATES / CERTIFICATE).read_bytes()
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize(
    ("name", "code"), [("gone.pdf", "file_missing"), ("expired.pdf", "file_changed")]
)
def test_a_certificate_that_is_not_what_was_uploaded_is_not_shown(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    run_id: UUID,
    name: str,
    code: str,
) -> None:
    use_certificate(admin, tenant, name)

    response = client.get(f"/checks/{run_id}/certificate", headers=headers)

    assert (response.status_code, response.json()["code"]) == (404, code)
    assert review(client, headers, run_id)["status"] == "queued"


def test_the_certificate_is_unavailable_while_storage_is_down(
    api_url: str, auth: AuthServer, headers: dict[str, str], run_id: UUID
) -> None:
    class Down(FolderStorage):
        def read(self, path: str) -> bytes:
            raise FileError(FileProblem.UNAVAILABLE)

    with client_for(api_url, auth.url, Down(CERTIFICATES)) as client:
        response = client.get(f"/checks/{run_id}/certificate", headers=headers)

    assert (response.status_code, response.json()["code"]) == (503, "unavailable")


# test_certificate.py covers every kind of value.
@pytest.mark.parametrize(("name", "value"), [(EXPIRY, "06/30/2027"), ("not_a_field", "x")])
def test_a_value_that_is_not_valid_is_refused(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    worker: Worker,
    run_id: UUID,
    name: str,
    value: str,
) -> None:
    worker.run_next_job()
    values = as_extracted(admin, run_id)["values"]

    response = client.post(
        f"/checks/{run_id}/confirmation",
        headers=headers,
        json=confirmation({**values, name: value}),
    )

    assert response.status_code == 422
    assert run_status(admin, run_id) == "awaiting_confirmation"


def test_no_field_is_left_empty_by_accident(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    worker: Worker,
    run_id: UUID,
) -> None:
    worker.run_next_job()
    valid = as_extracted(admin, run_id)
    values = valid["values"]
    without_one = {name: value for name, value in values.items() if name != EXPIRY}
    refused = [
        # Empty, but nobody said that it is not on the certificate.
        {"values": {**values, EXPIRY: None}, "not_on_certificate": valid["not_on_certificate"]},
        # Said to be missing, but with a value.
        {**confirmation({**values, EXPIRY: None}), "values": values},
        confirmation(without_one),
    ]

    for body in refused:
        response = client.post(f"/checks/{run_id}/confirmation", headers=headers, json=body)
        assert (response.status_code, response.json()["code"]) == (422, "invalid_fields")

    assert run_status(admin, run_id) == "awaiting_confirmation"


def test_a_value_to_check_needs_its_own_answer(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    worker: Worker,
    run_id: UUID,
) -> None:
    worker.run_next_job()
    admin.execute(
        """
        UPDATE app.extracted_fields SET status = 'unconfirmed'
        WHERE check_run_id = %s AND name = %s
        """,
        [run_id, EXPIRY],
    )
    fields = {field["name"]: field for field in review(client, headers, run_id)["fields"]}
    assert (fields[EXPIRY]["status"], fields[EXPIRY]["value"]) == ("unconfirmed", "2027-06-30")
    body = as_extracted(admin, run_id)

    refused = client.post(f"/checks/{run_id}/confirmation", headers=headers, json=body)
    assert (refused.status_code, refused.json()["code"]) == (422, "invalid_fields")
    assert run_status(admin, run_id) == "awaiting_confirmation"

    accepted = client.post(
        f"/checks/{run_id}/confirmation", headers=headers, json={**body, "compared": [EXPIRY]}
    )
    assert accepted.status_code == 204


def test_a_person_sees_the_remarks_and_answers_once_for_what_waits_for_them(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    worker: Worker,
    run_id: UUID,
) -> None:
    worker.run_next_job()
    assert review(client, headers, run_id)["remarks"] is None
    admin.execute(
        """
        UPDATE app.extracted_fields SET status = 'unconfirmed'
        WHERE check_run_id = %s AND name = %s
        """,
        [run_id, EXPIRY],
    )
    place = {"page": 1, "quote": "Event on 10/03/2026", "box": [40, 540.5, 192, 548]}
    admin.execute(
        "UPDATE app.check_runs SET remarks = %s WHERE id = %s",
        [Jsonb({"places": [place], "fields": [EXPIRY]}), run_id],
    )

    assert review(client, headers, run_id)["remarks"] == {
        "places": [
            {
                "page": 1,
                "quote": "Event on 10/03/2026",
                "box": {"left": 40, "top": 540.5, "right": 192, "bottom": 548},
            }
        ],
        "fields": [EXPIRY],
    }
    path, body = f"/checks/{run_id}/confirmation", as_extracted(admin, run_id)
    refused = client.post(path, headers=headers, json=body)
    assert (refused.status_code, refused.json()["code"]) == (422, "invalid_fields")
    accepted = client.post(path, headers=headers, json={**body, "remarks_change_nothing": True})
    assert accepted.status_code == 204
    assert events(admin, run_id)[-2:] == ["remarks_set_aside", "fields_confirmed"]


def test_nobody_answers_for_the_remarks_of_another_organization(
    admin: psycopg.Connection,
    client: TestClient,
    auth: AuthServer,
    worker: Worker,
    run_id: UUID,
) -> None:
    worker.run_next_job()
    admin.execute(
        "UPDATE app.check_runs SET remarks = %s WHERE id = %s",
        [Jsonb({"places": [], "fields": [EXPIRY]}), run_id],
    )
    other = signed_in(auth, create_tenant(admin, "Theirs").user_id)
    body = {**as_extracted(admin, run_id), "remarks_change_nothing": True}

    response = client.post(f"/checks/{run_id}/confirmation", headers=other, json=body)

    assert response.status_code == 404
    assert run_status(admin, run_id) == "awaiting_confirmation"


def test_only_one_of_two_confirmations_at_once_counts(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    worker: Worker,
    run_id: UUID,
) -> None:
    worker.run_next_job()
    body = as_extracted(admin, run_id)

    def confirm(_attempt: int) -> int:
        return client.post(f"/checks/{run_id}/confirmation", headers=headers, json=body).status_code

    with ThreadPoolExecutor(2) as people:
        assert sorted(people.map(confirm, range(2))) == [204, 409]
    assert job_statuses(admin, run_id) == ["completed", "queued"]


def test_an_unchanged_email_is_approved_as_it_is(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    awaiting_approval: tuple[UUID, UUID],
) -> None:
    run_id, draft_id = awaiting_approval

    response = client.post(f"/checks/{run_id}/decision", headers=headers, json=approval(draft_id))

    assert response.status_code == 204
    assert drafts(admin, run_id) == [draft_id]
    assert events(admin, run_id) == ["email_approved"]


def test_with_an_account_the_email_of_a_finished_check_needs_no_decision(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    worker: Worker,
) -> None:
    run_id = add_run(admin, tenant, as_of=EXPIRED)
    add_job(admin, tenant, run_id)
    worker.run_next_job()

    finished = review(client, headers, run_id)
    assert finished["status"] == "completed"
    email = finished["email"]
    assert (email["recipient"], email["decision"]) == ("office@example.com", None)

    response = client.post(
        f"/checks/{run_id}/decision", headers=headers, json=approval(UUID(email["id"]))
    )
    assert response.status_code == 409


def test_a_rejected_email_is_never_sent(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    worker: Worker,
) -> None:
    make_demo(admin, tenant)
    run_id = add_run(admin, tenant, as_of=EXPIRED)
    add_job(admin, tenant, run_id)
    worker.run_next_job()
    (draft_id,) = drafts(admin, run_id)

    response = client.post(
        f"/checks/{run_id}/decision",
        headers=headers,
        json={"decision": "rejected", "email_draft_id": str(draft_id)},
    )
    assert response.status_code == 204
    worker.run_next_job()

    finished = review(client, headers, run_id)
    email = finished["email"]
    assert (finished["status"], email["decision"], email["sent_at"]) == (
        "completed",
        "rejected",
        None,
    )
    assert inbox(admin, run_id) == []


# test_texts.py covers every kind of text.
@pytest.mark.parametrize("changes", [{"recipient": "nobody"}, {"body": " "}, {"decision": "maybe"}])
def test_an_email_that_cannot_be_sent_is_refused(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    awaiting_approval: tuple[UUID, UUID],
    changes: dict[str, str],
) -> None:
    run_id, draft_id = awaiting_approval

    response = client.post(
        f"/checks/{run_id}/decision", headers=headers, json=approval(draft_id, **changes)
    )

    assert response.status_code == 422
    assert (run_status(admin, run_id), decisions(admin, run_id)) == ("awaiting_approval", [])


def test_a_refused_decision_saves_no_edit(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    tenant: Tenant,
    awaiting_approval: tuple[UUID, UUID],
) -> None:
    run_id, draft_id = awaiting_approval
    body = approval(uuid4(), body="Edited")
    response = client.post(f"/checks/{run_id}/decision", headers=headers, json=body)
    assert (response.status_code, response.json()["code"]) == (409, "email_changed")
    assert run_status(admin, run_id) == "awaiting_approval"

    add_decision(admin, tenant, run_id, draft_id, "rejected")
    admin.execute("UPDATE app.check_runs SET status = 'completed' WHERE id = %s", [run_id])
    body = approval(draft_id, body="Edited")
    response = client.post(f"/checks/{run_id}/decision", headers=headers, json=body)
    assert (response.status_code, response.json()["code"]) == (409, "not_waiting")

    assert drafts(admin, run_id) == [draft_id]
    assert (decisions(admin, run_id), events(admin, run_id)) == (["rejected"], [])


def test_an_approval_and_a_rejection_at_once_leave_one_decision(
    admin: psycopg.Connection,
    client: TestClient,
    headers: dict[str, str],
    awaiting_approval: tuple[UUID, UUID],
) -> None:
    run_id, draft_id = awaiting_approval
    bodies = [
        approval(draft_id, body="Edited"),
        {"decision": "rejected", "email_draft_id": str(draft_id)},
    ]

    def decide(body: dict[str, str]) -> int:
        return client.post(f"/checks/{run_id}/decision", headers=headers, json=body).status_code

    with ThreadPoolExecutor(2) as people:
        answers = list(people.map(decide, bodies))

    assert sorted(answers) == [204, 409]
    winner = "approved" if answers[0] == 204 else "rejected"
    assert decisions(admin, run_id) == [winner]
    assert len(drafts(admin, run_id)) == (2 if winner == "approved" else 1)
    assert job_statuses(admin, run_id) == ["queued"]


def test_another_organizations_check_does_not_exist(
    admin: psycopg.Connection, client: TestClient, headers: dict[str, str]
) -> None:
    theirs = create_tenant(admin, "Theirs")
    run_id = add_run(admin, theirs, as_of=EXPIRED, status="awaiting_approval")
    draft_id = add_draft(admin, theirs, run_id)
    to_confirm = add_run(
        admin, theirs, as_of=EXPIRED, status="awaiting_confirmation", confirmed=False
    )
    values: dict[str, str | None] = dict.fromkeys(FieldName)

    for target in (run_id, to_confirm, uuid4()):
        answers = [
            client.get(f"/checks/{target}", headers=headers),
            client.get(f"/checks/{target}/certificate", headers=headers),
            client.post(
                f"/checks/{target}/confirmation", headers=headers, json=confirmation(values)
            ),
            client.post(f"/checks/{target}/decision", headers=headers, json=approval(draft_id)),
        ]
        assert [(answer.status_code, answer.json()["code"]) for answer in answers] == [
            (404, "not_found")
        ] * 4

    assert run_status(admin, run_id) == "awaiting_approval"
    assert run_status(admin, to_confirm) == "awaiting_confirmation"
    assert read(admin, "SELECT id FROM app.jobs WHERE check_run_id = %s", run_id) == []


@pytest.mark.parametrize("path", ["", "/certificate"])
def test_nothing_is_shown_without_signing_in(client: TestClient, run_id: UUID, path: str) -> None:
    assert client.get(f"/checks/{run_id}{path}").status_code == 401
