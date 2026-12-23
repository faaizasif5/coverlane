"""Starts the worker process. Installed as the `coverlane-worker` command."""

import signal
import sys
import traceback
from functools import partial
from threading import Event
from types import FrameType

import structlog

from coverlane.application.fields import CertificateReader
from coverlane.infrastructure.database import create_pool
from coverlane.infrastructure.groq_llm import GroqLlm
from coverlane.infrastructure.local_storage import LocalStorage
from coverlane.infrastructure.pdf_process import read_pdf_safely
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

    logger = structlog.get_logger(__name__)
    try:
        with (
            GroqLlm(settings.groq_api_key.get_secret_value(), settings.groq_model) as llm,
            create_pool(settings.worker_database_url.get_secret_value(), max_size=3) as pool,
        ):
            reader = CertificateReader(
                LocalStorage(settings.certificates_folder), read_pdf_safely, llm
            )
            logger.info("worker_started")
            Worker(pool, partial(run_check, reader, llm)).run(stop)
    except Exception as error:  # noqa: BLE001 - logged, then the process exits
        # Not the message, which could contain customer data. The stack shows only code.
        stack = "".join(traceback.format_tb(error.__traceback__))
        logger.critical("worker_crashed", error_type=type(error).__name__, stack=stack)
        sys.exit(1)


if __name__ == "__main__":
    main()
