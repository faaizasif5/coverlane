"""Runs a real worker process with a short lease, for tests that kill it.

Usage: python worker_process.py <database-url> [steps]

With a number of steps, it hangs once that many have saved their data. That is before LangGraph
saves its progress, so killing it there leaves the two out of step.
"""

import sys
import time
from collections.abc import Generator
from contextlib import contextmanager
from datetime import timedelta
from threading import Event
from uuid import UUID

import psycopg
from psycopg_pool import ConnectionPool

from coverlane.infrastructure.database import create_pool, organization_transaction
from coverlane.worker import handler
from coverlane.worker.runner import Worker


def hang_after(steps: int) -> None:
    saved = 0

    @contextmanager
    def transaction(pool: ConnectionPool, organization_id: UUID) -> Generator[psycopg.Connection]:
        nonlocal saved
        with organization_transaction(pool, organization_id) as connection:
            yield connection
        saved += 1
        if saved == steps:
            print("worker is hanging", flush=True)
            time.sleep(600)

    handler.organization_transaction = transaction


def main() -> None:
    database_url, *steps = sys.argv[1:]
    if steps:
        hang_after(int(steps[0]))
    with create_pool(database_url, max_size=3) as pool:
        worker = Worker(
            pool, handler.run_check, lease=timedelta(seconds=2), poll_interval_seconds=0.1
        )
        worker.run(Event())


if __name__ == "__main__":
    main()
