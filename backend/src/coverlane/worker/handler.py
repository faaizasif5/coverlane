from functools import partial

from psycopg_pool import ConnectionPool

from coverlane.application.checks import finish_check, request_approval, request_confirmation
from coverlane.application.fields import CertificateReader
from coverlane.application.jobs import ClaimedJob
from coverlane.application.llm import Llm
from coverlane.infrastructure.checkpoints import create_checkpointer
from coverlane.infrastructure.database import organization_transaction
from coverlane.infrastructure.fake_inbox import FakeInbox
from coverlane.worker.faults import JobFaults
from coverlane.worker.runner import JobOutcome
from coverlane.workflow.graph import Pause, StepContext, run_workflow

_OUTCOMES: dict[Pause | None, JobOutcome] = {
    None: finish_check,
    Pause.CONFIRM_FIELDS: request_confirmation,
    Pause.DECIDE_ON_EMAIL: request_approval,
}


def run_check(
    reader: CertificateReader, llm: Llm, pool: ConnectionPool, job: ClaimedJob
) -> JobOutcome:
    """Run the check until it finishes or needs a person."""
    faults = JobFaults(pool, job)
    faults.note_recovery()
    context = StepContext(
        job,
        partial(organization_transaction, pool, job.organization_id),
        faults.in_reader(reader),
        llm,
        faults.in_sender(FakeInbox(pool, job.organization_id)),
        faults.after_reading,
    )
    return _OUTCOMES[run_workflow(create_checkpointer(pool), context)]
