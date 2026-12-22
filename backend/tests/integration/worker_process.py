"""Runs a real worker process with a short lease, for tests that kill it.

Usage: python worker_process.py <database-url> [saves]

With a number of saves, it hangs after that many. That is before LangGraph
saves its progress, so killing it there leaves the two out of step.
"""

import sys
import time
from datetime import timedelta
from threading import Event

from crashes import interrupted_after
from recorded import run_check

from coverlane.infrastructure import fake_inbox
from coverlane.infrastructure.database import create_pool
from coverlane.worker import handler
from coverlane.worker.runner import Worker


def hang() -> None:
    print("worker is hanging", flush=True)
    time.sleep(600)


def main() -> None:
    database_url, *saves = sys.argv[1:]
    if saves:
        transaction = interrupted_after(int(saves[0]), hang)
        handler.organization_transaction = transaction
        fake_inbox.organization_transaction = transaction
    with create_pool(database_url, max_size=3) as pool:
        worker = Worker(pool, run_check, lease=timedelta(seconds=2), poll_interval_seconds=0.1)
        worker.run(Event())


if __name__ == "__main__":
    main()
