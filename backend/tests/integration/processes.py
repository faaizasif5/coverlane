"""Starts worker processes that tests can kill."""

import os
import subprocess
import sys
import time
from collections.abc import Callable, Generator
from contextlib import contextmanager
from pathlib import Path

TEST_WORKER = [sys.executable, str(Path(__file__).with_name("worker_process.py"))]
REAL_WORKER = [str(Path(sys.executable).with_name("coverlane-worker"))]


@contextmanager
def process(command: list[str], **env: str) -> Generator[subprocess.Popen[str]]:
    with subprocess.Popen(  # noqa: S603
        command, env=os.environ | env, stdout=subprocess.PIPE, text=True
    ) as child:
        try:
            yield child
        finally:
            child.kill()


def kill_worker_after(steps: int, worker_url: str) -> None:
    """Run a worker and kill it just after that many steps have saved their data."""
    with process([*TEST_WORKER, worker_url, str(steps)]) as doomed:
        assert doomed.stdout is not None
        assert "worker is hanging\n" in iter(doomed.stdout.readline, "")


def wait_until(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 20
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.05)
