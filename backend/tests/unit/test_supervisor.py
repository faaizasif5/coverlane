import sys
import time
from pathlib import Path
from threading import Event, Timer

import pytest

from coverlane.settings import ApiSettings, WorkerSettings
from coverlane.supervisor import Program, environment_for, supervise

SECONDS_TO_STOP = 5


def python(code: str) -> Program:
    return Program("test", [sys.executable, "-c", code], {})


WAITS = python("import time; time.sleep(60)")


@pytest.mark.parametrize("code", [0, 3])
def test_stops_everything_when_one_program_ends(code: int) -> None:
    started = time.monotonic()

    is_clean = supervise([python(f"raise SystemExit({code})"), WAITS], Event(), SECONDS_TO_STOP)

    assert not is_clean
    assert time.monotonic() - started < 30


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot ask to stop. CI runs this.")
def test_lets_every_program_finish_when_asked_to_stop(tmp_path: Path) -> None:
    programs = [_finishes_after_sigterm(tmp_path / name) for name in ("one", "two")]
    stop = Event()
    _set_once_ready(stop, tmp_path, count=2)

    assert supervise(programs, stop, SECONDS_TO_STOP)

    assert {(tmp_path / name).read_text() for name in ("one", "two")} == {"finished"}


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot ask to stop. CI runs this.")
def test_kills_a_program_that_does_not_stop(tmp_path: Path) -> None:
    ignores = python(
        "import pathlib, signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN);"
        f"pathlib.Path({str(tmp_path / 'one')!r}).write_text('ready'); time.sleep(60)"
    )
    stop = Event()
    _set_once_ready(stop, tmp_path, count=1)
    started = time.monotonic()

    assert not supervise([ignores], stop, seconds_to_stop=1)

    assert time.monotonic() - started < 30


def test_each_process_gets_only_its_own_settings() -> None:
    everything = {
        "PATH": "/bin",
        "PGSSLROOTCERT": "/app/ca.crt",
        "API_DATABASE_URL": "api",
        "WORKER_DATABASE_URL": "worker",
        "SUPABASE_SECRET_KEY": "storage",
        "GROQ_API_KEY": "llm",
        "DEMO_ENABLED": "true",
    }

    api = environment_for(ApiSettings, everything)
    worker = environment_for(WorkerSettings, everything)

    assert everything.keys() - api.keys() == {"WORKER_DATABASE_URL", "GROQ_API_KEY"}
    assert everything.keys() - worker.keys() == {"API_DATABASE_URL", "DEMO_ENABLED"}


def _finishes_after_sigterm(file: Path) -> Program:
    return python(
        "import pathlib, signal, threading;"
        "stop = threading.Event(); signal.signal(signal.SIGTERM, lambda *_: stop.set());"
        f"file = pathlib.Path({str(file)!r}); file.write_text('ready');"
        "stop.wait(60); file.write_text('finished')"
    )


def _set_once_ready(stop: Event, folder: Path, count: int) -> None:
    def check() -> None:
        if len([file for file in folder.iterdir() if file.read_text() == "ready"]) == count:
            stop.set()
        else:
            _set_once_ready(stop, folder, count)

    timer = Timer(0.05, check)
    timer.daemon = True
    timer.start()
