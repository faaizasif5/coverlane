"""Starts the worker process. Installed as the `coverlane-worker` command."""

import signal
from threading import Event
from types import FrameType

import structlog

from coverlane.infrastructure.database import create_pool
from coverlane.logging import configure_logging
from coverlane.settings import load_worker_settings
from coverlane.worker.handler import run_check
from coverlane.worker.runner import Worker


def main() -> None:
    settings = load_worker_settings()
    configure_logging(settings.log_level)
    stop = Event()

    def request_stop(_signal_number: int, _frame: FrameType | None) -> None:
        stop.set()

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)

    with create_pool(settings.worker_database_url.get_secret_value(), max_size=2) as pool:
        structlog.get_logger(__name__).info("worker_started")
        Worker(pool, run_check).run(stop)


if __name__ == "__main__":
    main()
