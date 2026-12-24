"""Runs the API and the worker in one container (ADR 6). The host restarts it if either ends."""

import os
import signal
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from threading import Event
from types import FrameType

import structlog

from coverlane.logging import configure_logging
from coverlane.settings import ApiSettings, WorkerSettings

# The host kills everything 30 seconds after it asks us to stop.
_SECONDS_TO_STOP = 20
# Less than that, or a live stream would hold the API until it is killed.
_SECONDS_FOR_OPEN_REQUESTS = 10
_POLL_SECONDS = 0.5

_logger = structlog.get_logger(__name__)


@dataclass(frozen=True)
class Program:
    name: str
    command: Sequence[str]
    environment: Mapping[str, str]


def environment_for(
    settings: type[ApiSettings | WorkerSettings], everything: Mapping[str, str]
) -> dict[str, str]:
    """Leave out what only the other process needs, so that it cannot leak from this one.

    This is no barrier against code that already runs in the container (ADR 23).
    """
    known = {name.upper() for each in (ApiSettings, WorkerSettings) for name in each.model_fields}
    foreign = known - {name.upper() for name in settings.model_fields}
    return {name: value for name, value in everything.items() if name.upper() not in foreign}


def supervise(
    programs: Sequence[Program], stop: Event, seconds_to_stop: float = _SECONDS_TO_STOP
) -> bool:
    """Run until asked to stop, or until one program ends. Then stop all of them.

    Return True only if we were asked and none had to be killed.
    """
    running: list[tuple[Program, subprocess.Popen[bytes]]] = []
    try:
        for program in programs:
            process = subprocess.Popen(program.command, env=program.environment)  # noqa: S603
            running.append((program, process))
        while not stop.wait(_POLL_SECONDS):
            for program, process in running:
                if process.poll() is not None:
                    _logger.error(
                        "program_ended", program=program.name, exit_code=process.returncode
                    )
                    return False
        _logger.info("stopping")
    finally:
        did_all_stop = _stop_all(running, seconds_to_stop)
    return did_all_stop


def _stop_all(running: list[tuple[Program, subprocess.Popen[bytes]]], seconds: float) -> bool:
    for _, process in running:
        process.terminate()
    did_all_stop = True
    deadline = time.monotonic() + seconds
    for program, process in running:
        try:
            process.wait(max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            # An interrupted job continues once its lease ends.
            _logger.warning("program_killed", program=program.name)
            process.kill()
            process.wait()
            did_all_stop = False
    return did_all_stop


def main() -> None:
    stop = Event()

    def request_stop(_signal_number: int, _frame: FrameType | None) -> None:
        stop.set()

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    configure_logging("INFO")

    api = [
        *(sys.executable, "-m", "uvicorn", "--factory", "coverlane.api.app:create_app"),
        *("--host", "0.0.0.0", "--port", os.environ.get("PORT", "10000")),  # noqa: S104
        *("--timeout-graceful-shutdown", str(_SECONDS_FOR_OPEN_REQUESTS)),
    ]
    worker = [sys.executable, "-m", "coverlane.worker"]
    programs = [
        Program("api", api, environment_for(ApiSettings, os.environ)),
        Program("worker", worker, environment_for(WorkerSettings, os.environ)),
    ]
    sys.exit(0 if supervise(programs, stop) else 1)


if __name__ == "__main__":
    main()
