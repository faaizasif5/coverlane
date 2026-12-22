from psycopg_pool import ConnectionPool

from coverlane.application.checks import finish_check
from coverlane.application.jobs import ClaimedJob
from coverlane.worker.runner import JobOutcome


def run_check(pool: ConnectionPool, job: ClaimedJob) -> JobOutcome:
    """Finish the run without checking anything yet. The workflow replaces this."""
    return finish_check
