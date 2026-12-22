from psycopg_pool import ConnectionPool

from coverlane.application.checks import finish_check
from coverlane.application.jobs import ClaimedJob
from coverlane.infrastructure.database import organization_transaction


def run_check(pool: ConnectionPool, job: ClaimedJob) -> None:
    """Finish the run without checking anything yet. The workflow replaces this."""
    with organization_transaction(pool, job.organization_id) as connection:
        finish_check(connection, job)
