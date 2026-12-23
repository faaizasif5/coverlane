"""Real Groq replies, recorded once, so tests never call a live LLM.

If a prompt or the PDF text changes, tests fail with NoRecordingError. Then record the replies
again from the backend folder, which calls Groq once for each:

uv run --env-file ../.env python tests/integration/recorded.py
"""

import hashlib
import json
from dataclasses import asdict
from functools import partial
from pathlib import Path

from folder_storage import FolderStorage

from coverlane.application.email_writer import Brief, write_email
from coverlane.application.extraction import extract_fields
from coverlane.application.fields import CertificateReader
from coverlane.application.llm import Llm, LlmReply, LlmRequest
from coverlane.infrastructure.groq_llm import GroqLlm
from coverlane.infrastructure.pdf_text import read_pdf
from coverlane.settings import load_llm_settings
from coverlane.worker import handler

CERTIFICATES = Path(__file__).parents[2] / "evals" / "data"
_REPLIES = Path(__file__).with_name("recorded_replies.json")
_CERTIFICATES_READ = ("complete_table", "expired")
VENDOR = "Northwind Example Roofing LLC"
ORGANIZATION = "Sample General Contractors Inc."
_ISSUES_DRAFTED = (
    "General liability expired on 2027-06-30.",
    "General liability expired on 2026-12-31.",
    # Of the "expired" certificate, for the browser test.
    "General liability expired on 2026-02-28.",
)


class NoRecordingError(Exception):
    """No reply was recorded for exactly this request."""


class RecordedLlm:
    def __init__(self) -> None:
        self.calls = 0
        self._replies: dict[str, str] = json.loads(_REPLIES.read_text(encoding="utf-8"))

    def complete(self, request: LlmRequest) -> LlmReply:
        self.calls += 1
        reply = self._replies.get(_key(request))
        if reply is None:
            raise NoRecordingError
        return LlmReply(reply, input_tokens=0, output_tokens=0)


def _key(request: LlmRequest) -> str:
    return hashlib.sha256(json.dumps(asdict(request), sort_keys=True).encode()).hexdigest()


# Reads PDFs without a separate process, which test_pdf_process.py covers.
llm = RecordedLlm()
reader = CertificateReader(FolderStorage(CERTIFICATES), read_pdf, llm)
run_check = partial(handler.run_check, reader, llm)


class _Recorder:
    """Asks the real LLM, except for requests that already have a reply."""

    def __init__(self, real: Llm) -> None:
        self._real = real
        self._known: dict[str, str] = json.loads(_REPLIES.read_text(encoding="utf-8"))
        self.replies: dict[str, str] = {}

    def complete(self, request: LlmRequest) -> LlmReply:
        key = _key(request)
        text = self._known.get(key) or self._real.complete(request).text
        self.replies[key] = text
        return LlmReply(text, input_tokens=0, output_tokens=0)


def _record() -> None:
    settings = load_llm_settings()
    with GroqLlm(settings.groq_api_key.get_secret_value(), settings.groq_model) as real:
        recorder = _Recorder(real)
        for name in _CERTIFICATES_READ:
            extract_fields(recorder, read_pdf((CERTIFICATES / f"{name}.pdf").read_bytes()))
        for issue in _ISSUES_DRAFTED:
            # Fails if the reply does not pass the checks, so nothing is saved.
            write_email(recorder, Brief(VENDOR, ORGANIZATION, (issue,)))
    text = json.dumps(recorder.replies, indent=2)
    _REPLIES.write_text(text + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    _record()
