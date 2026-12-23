"""Starts and confirms checks of samples as a guest, with a worker that can use nothing else."""

from functools import partial
from typing import Any

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import ConnectionPool

from coverlane.application.fields import CertificateReader
from coverlane.application.llm import LlmReply, LlmRequest
from coverlane.infrastructure.pdf_text import read_pdf
from coverlane.worker.handler import run_check
from coverlane.worker.runner import Worker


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


UNUSED = Unused()


def sample_worker(pool: ConnectionPool) -> Worker:
    # Reads PDFs without a separate process, which test_pdf_process.py covers.
    reader = CertificateReader(UNUSED, read_pdf, UNUSED)
    return Worker(pool, partial(run_check, reader, UNUSED))


def start(client: TestClient, vendor_id: str, sample: str, fault: str | None = None) -> str:
    response = client.post(f"/vendors/{vendor_id}/samples", json={"sample": sample, "fault": fault})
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


def approve(client: TestClient, check_id: str) -> None:
    email: dict[str, Any] = client.get(f"/checks/{check_id}").json()["email"]
    decision = {name: email[name] for name in ("recipient", "subject", "body")}
    response = client.post(
        f"/checks/{check_id}/decision",
        json=decision | {"decision": "approved", "email_draft_id": email["id"]},
    )
    assert response.status_code == 204, response.text
