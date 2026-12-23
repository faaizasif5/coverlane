"""Certificates that are part of the app, with LLM replies that were recorded once.

Checking a sample never calls the LLM. See docs/adr/0019-guest-demo-and-limits.md.
"""

import json
from datetime import date
from enum import StrEnum
from functools import cache
from pathlib import Path

import psycopg

from coverlane.application.jobs import ClaimedJob
from coverlane.application.llm import LlmError, LlmProblem, LlmReply, LlmRequest, request_key

FOLDER = Path(__file__).parents[1] / "samples"
REPLIES = FOLDER / "replies.json"

# Fixed, so that a sample's result does not change as time passes.
SAMPLE_DATE = date(2026, 12, 1)


class Sample(StrEnum):
    """Each is the name of a PDF in the folder."""

    EXPIRED = "expired"
    CORRECTED = "corrected"
    HIDDEN_INSTRUCTIONS = "hidden_instructions"


def sample_pdf(sample: Sample) -> bytes:
    return (FOLDER / f"{sample}.pdf").read_bytes()


class SavedReplies:
    """An LLM that only knows the replies in the folder."""

    def complete(self, request: LlmRequest) -> LlmReply:
        reply = _saved_replies().get(request_key(request))
        if reply is None:
            raise LlmError(LlmProblem.NOT_SAVED)
        return LlmReply(reply, input_tokens=0, output_tokens=0)


@cache
def _saved_replies() -> dict[str, str]:
    return json.loads(REPLIES.read_text(encoding="utf-8"))


def is_sample(connection: psycopg.Connection, job: ClaimedJob) -> bool:
    """Say whether the run checks a sample."""
    row = connection.execute(
        """
        SELECT FROM app.check_runs AS run
        JOIN app.certificates AS certificate
          ON certificate.organization_id = run.organization_id
          AND certificate.id = run.certificate_id
        WHERE run.organization_id = %s AND run.id = %s AND certificate.sample IS NOT NULL
        """,
        [job.organization_id, job.check_run_id],
    ).fetchone()
    return row is not None
