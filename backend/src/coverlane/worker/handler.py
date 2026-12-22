from functools import partial

from psycopg_pool import ConnectionPool

from coverlane.application.checks import finish_check, request_approval
from coverlane.application.jobs import ClaimedJob
from coverlane.infrastructure.checkpoints import create_checkpointer
from coverlane.infrastructure.database import organization_transaction
from coverlane.infrastructure.fake_inbox import FakeInbox
from coverlane.worker.runner import JobOutcome
from coverlane.workflow.graph import StepContext, run_workflow


def run_check(pool: ConnectionPool, job: ClaimedJob) -> JobOutcome:
    """Run the check until it finishes or needs a person."""
    context = StepContext(
        job,
        partial(organization_transaction, pool, job.organization_id),
        FakeInbox(pool, job.organization_id),
    )
    finished = run_workflow(create_checkpointer(pool), context)
    return finish_check if finished else request_approval
