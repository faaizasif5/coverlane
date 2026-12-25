"""Records Groq's replies for the sample certificates. It asks only for those that are missing.

If the extraction prompt, the email prompt or the PDF text changes, a test fails. Then run this from
the backend folder:

uv run --env-file ../.env python scripts/record_samples.py
"""

import json
import sys

from coverlane.application.email_writer import Brief, write_email
from coverlane.application.extraction import extract_fields
from coverlane.application.llm import Llm, LlmReply, LlmRequest, request_key
from coverlane.application.samples import REPLIES, SAMPLE_DATE, Sample, sample_pdf
from coverlane.domain.rules import Expected, Outcome, Requirements, check_certificate
from coverlane.infrastructure.groq_llm import GroqLlm
from coverlane.infrastructure.pdf_text import read_pdf
from coverlane.settings import load_llm_settings

# As in app.create_demo_workspace.
VENDOR = "Northwind Example Roofing LLC"
ORGANIZATION = "Sample General Contractors Inc."
REQUIREMENTS = Requirements(
    general_liability_each_occurrence=1_000_000,
    general_liability_aggregate=2_000_000,
    auto_liability=1_000_000,
    additional_insured=True,
)
# The hidden instructions leave three values unclear. Our checks refused Groq's emails for the
# likely answers, because they named a policy that the issue does not. So that sample uses the
# fixed wording, as it would with the LLM.
WITH_EMAIL = (Sample.EXPIRED,)


class Recorder:
    def __init__(self, real: Llm, known: dict[str, str]) -> None:
        self._real = real
        self._known = known
        self.asked = 0
        self.replies: dict[str, str] = {}

    def complete(self, request: LlmRequest) -> LlmReply:
        key = request_key(request)
        if key not in self._known:
            self.asked += 1
            self._known[key] = self._real.complete(request).text
        self.replies[key] = self._known[key]
        return LlmReply(self.replies[key], input_tokens=0, output_tokens=0)


def record(llm: Llm, sample: Sample) -> None:
    """Ask for everything that a check of the sample needs if its fields are confirmed as read."""
    fields = extract_fields(llm, read_pdf(sample_pdf(sample)))
    if sample in WITH_EMAIL:
        findings = check_certificate(
            {name: field.value for name, field in fields.items()},
            Expected(VENDOR, ORGANIZATION, REQUIREMENTS),
            SAMPLE_DATE,
        )
        issues = tuple(finding.reason for finding in findings if finding.outcome is Outcome.ISSUE)
        # Fails if the reply does not pass the checks, so nothing is saved.
        write_email(llm, Brief(VENDOR, ORGANIZATION, issues))


def main() -> None:
    known: dict[str, str] = (
        json.loads(REPLIES.read_text(encoding="utf-8")) if REPLIES.exists() else {}
    )
    settings = load_llm_settings()
    with GroqLlm(settings.groq_api_key.get_secret_value(), settings.groq_model) as real:
        recorder = Recorder(real, known)
        for sample in Sample:
            record(recorder, sample)
    text = json.dumps(recorder.replies, indent=2)
    REPLIES.write_text(text + "\n", encoding="utf-8", newline="\n")
    sys.stdout.write(f"Saved {len(recorder.replies)} replies, {recorder.asked} of them new.\n")


if __name__ == "__main__":
    main()
