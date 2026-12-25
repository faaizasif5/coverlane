"""Starts the worker process. Installed as the `coverlane-worker` command."""

import sys
import traceback
from functools import partial

import structlog

from coverlane.application.fields import CertificateReader
from coverlane.application.picture import PictureReader
from coverlane.infrastructure.database import create_pool
from coverlane.infrastructure.groq_llm import GroqLlm
from coverlane.infrastructure.pdf_process import draw_page_safely, read_pdf_safely
from coverlane.infrastructure.supabase_storage import SupabaseStorage
from coverlane.logging import configure_logging
from coverlane.settings import LlmSettings, load_worker_settings
from coverlane.stop_signals import stop_event
from coverlane.worker.handler import run_check
from coverlane.worker.runner import Worker


def create_vision_llm(settings: LlmSettings) -> GroqLlm:
    return GroqLlm(
        settings.groq_api_key.get_secret_value(),
        settings.groq_vision_model,
        # Groq's free limit is 1,000 a minute. The longest reply in our trial needed 950.
        max_output_tokens=950,
        reasoning="none",
        timeout_seconds=60,
    )


def main() -> None:
    settings = load_worker_settings()
    configure_logging(settings.log_level)
    stop = stop_event()

    logger = structlog.get_logger(__name__)
    try:
        with (
            GroqLlm(settings.groq_api_key.get_secret_value(), settings.groq_model) as llm,
            create_vision_llm(settings) as vision_llm,
            SupabaseStorage(
                settings.supabase_url, settings.supabase_secret_key.get_secret_value()
            ) as storage,
            create_pool(settings.worker_database_url.get_secret_value(), max_size=3) as pool,
        ):
            pictures = PictureReader(draw_page_safely, vision_llm)
            reader = CertificateReader(
                storage,
                read_pdf_safely,
                llm,
                pictures=pictures if settings.groq_vision_model else None,
            )
            logger.info("worker_started", reads_pictures=bool(settings.groq_vision_model))
            Worker(pool, partial(run_check, reader, llm)).run(stop)
    except Exception as error:  # noqa: BLE001 - logged, then the process exits
        # Not the message, which could contain customer data. The stack shows only code.
        stack = "".join(traceback.format_tb(error.__traceback__))
        logger.critical("worker_crashed", error_type=type(error).__name__, stack=stack)
        sys.exit(1)


if __name__ == "__main__":
    main()
