"""Makes one step of a run fail, if its visitor asked for that. See ADR 20.

The database decides whether a fault happens, so a run without one works as if this did not exist.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace

from psycopg_pool import ConnectionPool

from coverlane.application.email import EmailSender, OutgoingEmail
from coverlane.application.faults import Fault, record_continued, take_fault
from coverlane.application.fields import CertificateReader
from coverlane.application.jobs import ClaimedJob
from coverlane.application.llm import Llm, LlmReply, LlmRequest
from coverlane.domain.document import Document
from coverlane.infrastructure.database import organization_transaction


class SimulatedCrashError(BaseException):
    """Stands in for a killed worker, so no error handling for steps or jobs may catch it."""


@dataclass(frozen=True)
class _DamagingLlm:
    llm: Llm
    happens: Callable[[Fault], bool]

    def complete(self, request: LlmRequest) -> LlmReply:
        reply = self.llm.complete(request)
        if self.happens(Fault.DAMAGED_REPLY):
            return replace(reply, text=reply.text[: len(reply.text) // 2])
        return reply


@dataclass(frozen=True)
class _ForgetfulSender:
    sender: EmailSender
    happens: Callable[[Fault], bool]

    def send(self, email: OutgoingEmail) -> str:
        message_id = self.sender.send(email)
        if self.happens(Fault.LOST_EMAIL_REPLY):
            raise TimeoutError
        return message_id


@dataclass(frozen=True)
class JobFaults:
    pool: ConnectionPool
    job: ClaimedJob

    def in_reader(self, reader: CertificateReader) -> CertificateReader:
        def read_pdf(data: bytes) -> Document:
            if self._happens(Fault.PDF_TIMEOUT):
                raise TimeoutError
            return reader.read_pdf(data)

        return replace(
            reader,
            read_pdf=read_pdf,
            saved_replies=_DamagingLlm(reader.saved_replies, self._happens),
        )

    def in_sender(self, sender: EmailSender) -> EmailSender:
        return _ForgetfulSender(sender, self._happens)

    def after_reading(self) -> None:
        if self._happens(Fault.WORKER_CRASH):
            raise SimulatedCrashError

    def note_recovery(self) -> None:
        if self.job.attempt > 1:
            with organization_transaction(self.pool, self.job.organization_id) as connection:
                record_continued(connection, self.job)

    def _happens(self, fault: Fault) -> bool:
        with organization_transaction(self.pool, self.job.organization_id) as connection:
            return take_fault(connection, self.job, fault)
