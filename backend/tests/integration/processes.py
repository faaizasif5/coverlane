"""Starts worker processes that tests can kill."""

import os
import subprocess
import sys
import time
from collections.abc import Callable, Generator
from contextlib import contextmanager
from pathlib import Path

TEST_WORKER = [sys.executable, str(Path(__file__).with_name("worker_process.py"))]
# Nothing listens there, so a real worker can never reach Groq or Supabase.
UNREACHABLE_SERVICES = {
    "GROQ_API_KEY": "unused",
    "GROQ_BASE_URL": "http://127.0.0.1:9",
    "SUPABASE_URL": "http://127.0.0.1:9",
    "SUPABASE_SECRET_KEY": "sb_secret_unused",
}
REAL_WORKER = [str(Path(sys.executable).with_name("coverlane-worker"))]


@contextmanager
def process(command: list[str], **env: str) -> Generator[subprocess.Popen[str]]:
    with subprocess.Popen(  # noqa: S603
        command,
        env=os.environ | UNREACHABLE_SERVICES | env,
        stdout=subprocess.PIPE,
        text=True,
    ) as child:
        try:
            yield child
        finally:
            child.kill()


def kill_worker_after(saves: int, worker_url: str) -> None:
    """Run a worker and kill it just after that many saves."""
    with process([*TEST_WORKER, worker_url, str(saves)]) as doomed:
        assert doomed.stdout is not None
        assert "worker is hanging\n" in iter(doomed.stdout.readline, "")


def wait_until(condition: Callable[[], bool]) -> None:
    # A real worker needs about 10 seconds alone, and longer when other tests run beside it.
    deadline = time.monotonic() + 60
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.05)
