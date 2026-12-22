"""Runs a real worker process with a short lease, for tests that kill it.

Usage: python worker_process.py <database-url> <finish|hang>
"""

import sys
import time
from datetime import timedelta
from threading import Event
from typing import NoReturn

from psycopg_pool import ConnectionPool

from coverlane.application.jobs import ClaimedJob
from coverlane.infrastructure.database import create_pool
from coverlane.worker.handler import run_check
from coverlane.worker.runner import Worker


def hang(pool: ConnectionPool, job: ClaimedJob) -> NoReturn:
    print("handler is hanging", flush=True)
    while True:
        time.sleep(600)


def main() -> None:
    database_url, mode = sys.argv[1:]
    with create_pool(database_url, max_size=2) as pool:
        worker = Worker(
            pool,
            hang if mode == "hang" else run_check,
            lease=timedelta(seconds=2),
            poll_interval_seconds=0.1,
        )
        worker.run(Event())


if __name__ == "__main__":
    main()
