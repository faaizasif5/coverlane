import json
import logging
import logging.config
from collections.abc import Iterator

import pytest
import structlog
from uvicorn.config import LOGGING_CONFIG

from coverlane.logging import configure_logging

UVICORN_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")


@pytest.fixture
def uvicorn_default_logging() -> Iterator[None]:
    """Set up logging as Uvicorn does before it creates the app."""
    logging.config.dictConfig(LOGGING_CONFIG)
    yield
    for name in UVICORN_LOGGERS:
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.setLevel(logging.NOTSET)
        logger.propagate = True


def test_application_logs_are_json(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")

    structlog.get_logger("coverlane").info("run_started", run_id="run-1")

    entry = json.loads(capsys.readouterr().out)
    assert entry["event"] == "run_started"
    assert entry["run_id"] == "run-1"
    assert entry["level"] == "info"
    assert "timestamp" in entry


@pytest.mark.usefixtures("uvicorn_default_logging")
@pytest.mark.parametrize("name", UVICORN_LOGGERS)
def test_web_server_logs_are_json(name: str, capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")

    logging.getLogger(name).info("Started server on port %d", 8000)

    output = capsys.readouterr()
    assert json.loads(output.out)["event"] == "Started server on port 8000"
    assert output.err == ""


@pytest.mark.usefixtures("uvicorn_default_logging")
def test_the_level_applies_to_web_server_logs(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("WARNING")

    logging.getLogger("uvicorn.access").info("ignored")

    output = capsys.readouterr()
    assert output.out == ""
    assert output.err == ""


def test_messages_below_the_level_are_dropped(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("WARNING")

    structlog.get_logger("coverlane").info("ignored")

    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("name", ["psycopg", "psycopg.pool", "pdfminer.pdfinterp"])
def test_messages_that_can_hold_private_data_are_not_logged(
    name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging("DEBUG")

    logging.getLogger(name).error("connection to host=db.example user=api failed")

    output = capsys.readouterr()
    assert "db.example" not in output.out + output.err
