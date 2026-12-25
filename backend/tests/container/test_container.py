"""Runs the real image as the host does. Usage: pnpm container:test"""

import json
import subprocess
import time
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from tests.integration.databases import create_database, drop_database
from tests.scans import PAGE, scan

REPOSITORY = Path(__file__).parents[3]
IMAGE = "coverlane:test"
DATABASE = "coverlane_container"
# Shares its network, so the database is on "this computer" for the container too.
NETWORK = "container:supabase_db_coverlane"
SETTINGS = {
    "API_DATABASE_URL": f"postgresql://coverlane_api:local-api@127.0.0.1:5432/{DATABASE}",
    "WORKER_DATABASE_URL": f"postgresql://coverlane_worker:local-worker@127.0.0.1:5432/{DATABASE}",
    # Nothing listens there, and no test here needs them.
    "SUPABASE_URL": "http://127.0.0.1:9",
    "SUPABASE_SECRET_KEY": "sb_secret_unused",
    "GROQ_API_KEY": "unused",
}
FIND = """
import os, pathlib, sys
for folder in pathlib.Path("/proc").glob("[0-9]*"):
    is_this_search = folder.name == str(os.getpid())
    if not is_this_search and sys.argv[1] in (folder / "cmdline").read_text().split("\\0"):
        print(folder.name)
"""


def docker(*arguments: str) -> str:
    result = subprocess.run(  # noqa: S603
        ["docker", *arguments],  # noqa: S607
        cwd=REPOSITORY,
        capture_output=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


@pytest.fixture(scope="module", autouse=True)
def image() -> None:
    # A build argument is what Render makes of every setting.
    docker("build", "--tag", IMAGE, "--build-arg", "GROQ_API_KEY=must-not-be-saved", ".")


@pytest.fixture(scope="module", autouse=True)
def database() -> Iterator[None]:
    create_database(DATABASE)
    yield
    drop_database(DATABASE)


@pytest.fixture
def container() -> Iterator[str]:
    options = [f"--env={name}={value}" for name, value in SETTINGS.items()]
    limits = ["--memory=512m", "--memory-swap=512m", f"--network={NETWORK}"]
    container = docker("run", "--detach", *limits, *options, IMAGE)
    try:
        _wait_until(lambda: "worker_started" in docker("logs", container))
        _wait_until(lambda: _answers(container, "/health"))
        yield container
    finally:
        docker("rm", "--force", container)


def test_both_processes_run_without_root_and_with_their_own_settings(container: str) -> None:
    assert _answers(container, "/alive")
    assert docker("exec", container, "id", "-u") != "0"
    api = _environment_of(container, "uvicorn")
    worker = _environment_of(container, "coverlane.worker")
    assert "SUPABASE_SECRET_KEY" in api & worker
    assert not {"GROQ_API_KEY", "WORKER_DATABASE_URL"} & api
    assert "API_DATABASE_URL" not in worker


def test_a_stop_is_clean_and_faster_than_the_host_allows(container: str) -> None:
    started = time.monotonic()

    docker("stop", "--time=30", container)

    assert time.monotonic() - started < 25
    assert _exit_code(container) == 0


@pytest.mark.parametrize("name", ["uvicorn", "coverlane.worker"])
def test_the_container_ends_with_an_error_when_a_process_dies(container: str, name: str) -> None:
    process_id = _find(container, name)

    docker("exec", container, "python", "-c", f"import os; os.kill({process_id}, 9)")

    _wait_until(lambda: not _is_running(container))
    assert _exit_code(container) == 1


def test_the_image_holds_no_secrets_and_no_tools_for_development() -> None:
    assert "must-not-be-saved" not in docker("history", "--no-trunc", IMAGE)
    configuration = json.loads(docker("inspect", IMAGE))[0]["Config"]["Env"]
    assert not [each for each in configuration if "must-not-be-saved" in each]
    files = docker("run", "--rm", IMAGE, "find", "/app", "-name", ".env*", "-o", "-name", "pytest")
    assert files == ""


def test_the_driver_finds_the_certificate_that_proves_who_the_database_is() -> None:
    code = (
        "import os, ssl\n"
        "path = os.environ['PGSSLROOTCERT']\n"
        "names = ssl.create_default_context(cafile=path).get_ca_certs()[0]['subject']\n"
        "print(dict(each[0] for each in names)['commonName'])"
    )
    assert docker("run", "--rm", IMAGE, "python", "-c", code) == "Supabase Root 2021 CA"


def test_a_scan_can_be_drawn_within_the_limits(container: str) -> None:
    """Beside the API and the worker, with 512 MB for all of them."""
    code = (
        "import sys\n"
        "from coverlane.infrastructure.pdf_process import draw_page_safely, read_pdf_safely\n"
        "data = sys.stdin.buffer.read()\n"
        "print(read_pdf_safely(data).scanned, len(draw_page_safely(data, 1)))"
    )

    result = subprocess.run(  # noqa: S603
        ["docker", "exec", "--interactive", container, "python", "-c", code],  # noqa: S607
        input=scan(PAGE, dots_per_inch=300),
        capture_output=True,
        check=False,
    )

    assert result.stdout.decode().split() == ["True", "2"], result.stderr.decode()
    assert _is_running(container)


def _find(container: str, name: str) -> str:
    process_id = docker("exec", container, "python", "-c", FIND, name).split()
    assert len(process_id) == 1, f"expected one {name}, found {process_id}"
    return process_id[0]


def _environment_of(container: str, name: str) -> set[str]:
    text = docker("exec", container, "cat", f"/proc/{_find(container, name)}/environ")
    return {each.split("=")[0] for each in text.split("\0")}


def _answers(container: str, path: str) -> bool:
    code = (
        "import urllib.request as r, sys\n"
        f"try: r.urlopen('http://127.0.0.1:10000{path}', timeout=5)\n"
        "except OSError: print('no')\n"
        "else: print('yes')"
    )
    return docker("exec", container, "python", "-c", code) == "yes"


def _is_running(container: str) -> bool:
    return docker("inspect", "--format={{.State.Running}}", container) == "true"


def _exit_code(container: str) -> int:
    return int(docker("inspect", "--format={{.State.ExitCode}}", container))


def _wait_until(condition: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 60
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.5)
