"""Real Groq replies, recorded once, so tests never call a live LLM.

If the prompt or the PDF text changes, tests fail with NoRecordingError. Then run the trial
(see evals/trial.py) and save its replies again with:

uv run python tests/integration/recorded.py evals/results/<file>.json
"""

import hashlib
import json
import sys
from dataclasses import asdict
from functools import partial
from pathlib import Path

from coverlane.application.extraction import extract_fields
from coverlane.application.fields import CertificateReader
from coverlane.application.llm import LlmReply, LlmRequest
from coverlane.infrastructure.local_storage import LocalStorage
from coverlane.infrastructure.pdf_text import read_pdf
from coverlane.worker import handler

CERTIFICATES = Path(__file__).parents[2] / "evals" / "data"
_REPLIES = Path(__file__).with_name("recorded_replies.json")
_RECORDED = ("complete_table", "expired")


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
reader = CertificateReader(LocalStorage(CERTIFICATES), read_pdf, RecordedLlm())
run_check = partial(handler.run_check, reader)


def _save_recordings(results: Path) -> None:
    trial = json.loads(results.read_text(encoding="utf-8"))
    replies: dict[str, str] = {}

    class Recorder:
        def __init__(self, reply: str) -> None:
            self._reply = reply

        def complete(self, request: LlmRequest) -> LlmReply:
            replies[_key(request)] = self._reply
            return LlmReply(self._reply, input_tokens=0, output_tokens=0)

    for certificate in trial["certificates"]:
        name = certificate["certificate"]
        if name in _RECORDED:
            document = read_pdf((CERTIFICATES / f"{name}.pdf").read_bytes())
            extract_fields(Recorder(certificate["reply"]), document)
    _REPLIES.write_text(json.dumps(replies, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    _save_recordings(Path(sys.argv[1]))
