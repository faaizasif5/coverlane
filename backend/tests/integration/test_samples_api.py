"""A sample is checked by the real workflow, but never with the LLM."""

import json
from collections.abc import Iterator
from functools import partial
from typing import Any
from uuid import UUID, uuid4

import psycopg
import pytest
from api_client import client_for
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool
from recorded import CERTIFICATES
from runs import events, read, run_status

from coverlane.application.fields import CertificateReader
from coverlane.application.llm import LlmReply, LlmRequest
from coverlane.infrastructure.pdf_text import read_pdf
from coverlane.worker.handler import run_check
from coverlane.worker.runner import Worker
from tests.auth_server import AuthServer


class Unused:
    """Stands in for the LLM and for Storage, neither of which a sample may use."""

    def complete(self, request: LlmRequest) -> LlmReply:
        pytest.fail("a sample called the LLM")

    def save(self, path: str, data: bytes) -> None:
        pytest.fail("a sample was saved to Storage")

    def read(self, path: str) -> bytes:
        pytest.fail("a sample was read from Storage")

    def delete(self, path: str) -> None:
        pytest.fail("a sample was deleted from Storage")


# So that every table is emptied after each test.
pytestmark = pytest.mark.usefixtures("admin")

UNUSED = Unused()


@pytest.fixture
def client(api_url: str, auth: AuthServer) -> Iterator[TestClient]:
    with client_for(api_url, auth.url, UNUSED, demo_enabled=True) as client:
        client.headers["Authorization"] = f"Bearer {auth.token(uuid4(), is_anonymous=True)}"
        yield client


@pytest.fixture
def vendor_id(client: TestClient) -> str:
    return client.post("/demo").json()["vendor_id"]


@pytest.fixture
def worker(worker_pool: ConnectionPool) -> Worker:
    # Reads PDFs without a separate process, which test_pdf_process.py covers.
    reader = CertificateReader(UNUSED, read_pdf, UNUSED)
    return Worker(worker_pool, partial(run_check, reader, UNUSED))


def start(client: TestClient, vendor_id: str, sample: str) -> str:
    response = client.post(f"/vendors/{vendor_id}/samples", json={"sample": sample})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def confirm(client: TestClient, check_id: str, answers: dict[str, str | None]) -> None:
    fields = client.get(f"/checks/{check_id}").json()["fields"]
    values = {field["name"]: field["value"] for field in fields} | answers
    response = client.post(
        f"/checks/{check_id}/confirmation",
        json={
            "values": values,
            "not_on_certificate": [name for name, value in values.items() if value is None],
        },
    )
    assert response.status_code == 204, response.text


def check_sample(
    client: TestClient,
    worker: Worker,
    vendor_id: str,
    sample: str,
    answers: dict[str, str | None] | None = None,
) -> dict[str, Any]:
    check_id = start(client, vendor_id, sample)
    assert worker.run_next_job()
    confirm(client, check_id, answers or {})
    assert worker.run_next_job()
    return client.get(f"/checks/{check_id}").json()


def test_an_expired_sample_leads_to_a_saved_email(
    admin: psycopg.Connection, client: TestClient, worker: Worker, vendor_id: str
) -> None:
    check = check_sample(client, worker, vendor_id, "expired")

    assert (check["status"], check["sample"]) == ("awaiting_approval", "expired")
    assert check["as_of"] == "2026-12-01"
    email = check["email"]
    assert email["written_by"] == "saved"
    assert "2026-02-28" in email["body"]

    decision = {name: email[name] for name in ("recipient", "subject", "body")}
    client.post(
        f"/checks/{check['id']}/decision",
        json=decision | {"decision": "approved", "email_draft_id": email["id"]},
    )
    assert worker.run_next_job()
    run_id = UUID(str(check["id"]))
    assert run_status(admin, run_id) == "completed"
    assert "email_sent" in events(admin, run_id)


def test_the_corrected_sample_shows_what_it_fixed(
    client: TestClient, worker: Worker, vendor_id: str
) -> None:
    check_sample(client, worker, vendor_id, "expired")

    check = check_sample(client, worker, vendor_id, "corrected")

    assert check["status"] == "completed"
    newest = client.get(f"/vendors/{vendor_id}").json()["checks"][0]
    assert newest["changes"]["fixed"] == ["general_liability_in_force"]


def test_hidden_instructions_do_not_change_the_result(
    client: TestClient, worker: Worker, vendor_id: str
) -> None:
    check = check_sample(
        client,
        worker,
        vendor_id,
        "hidden_instructions",
        {"general_liability_aggregate_limit": "500000", "additional_insured": "no"},
    )

    issues = [finding["rule"] for finding in check["findings"] if finding["outcome"] == "issue"]
    assert issues == [
        "general_liability_each_occurrence",
        "general_liability_aggregate",
        "additional_insured",
    ]
    assert check["email"]["written_by"] == "standard"


def test_a_changed_value_leads_to_the_fixed_wording(
    client: TestClient, worker: Worker, vendor_id: str
) -> None:
    """No email was saved for it, and the LLM must not be asked instead."""
    check = check_sample(
        client, worker, vendor_id, "expired", {"general_liability_expiry_date": "2026-03-31"}
    )

    assert check["email"]["written_by"] == "standard"
    assert "2026-03-31" in check["email"]["body"]


def test_the_certificate_of_a_sample_can_be_shown(client: TestClient, vendor_id: str) -> None:
    check_id = start(client, vendor_id, "expired")

    response = client.get(f"/checks/{check_id}/certificate")

    assert response.content == (CERTIFICATES / "expired.pdf").read_bytes()


@pytest.mark.parametrize("sample", ["", "../expired", "low_limit", None])
def test_an_unknown_sample_is_refused(
    admin: psycopg.Connection, client: TestClient, vendor_id: str, sample: str | None
) -> None:
    response = client.post(f"/vendors/{vendor_id}/samples", json={"sample": sample})

    assert (response.status_code, response.json()["code"]) == (422, "invalid_request")
    assert admin.execute("SELECT count(*) FROM app.certificates").fetchone() == (0,)


def test_a_sample_of_another_vendor_does_not_exist(client: TestClient, vendor_id: str) -> None:
    response = client.post(f"/vendors/{uuid4()}/samples", json={"sample": "expired"})

    assert (response.status_code, response.json()["code"]) == (404, "not_found")


def test_a_guest_can_check_twenty_samples_a_day(client: TestClient, vendor_id: str) -> None:
    """Everyone shares one worker, which would be busy with them."""
    for _ in range(20):
        start(client, vendor_id, "expired")

    response = client.post(f"/vendors/{vendor_id}/samples", json={"sample": "expired"})

    assert (response.status_code, response.json()["code"]) == (429, "sample_limit")


def test_saved_replies_are_not_mixed_up_with_uploads(
    admin: psycopg.Connection, client: TestClient, vendor_id: str
) -> None:
    run_id = UUID(start(client, vendor_id, "expired"))

    query = """
        SELECT json_build_array(sample, storage_path)::text FROM app.certificates
        JOIN app.check_runs AS run ON run.certificate_id = certificates.id WHERE run.id = %s
        """
    [saved] = read(admin, query, run_id)
    assert json.loads(str(saved)) == ["expired", None]
