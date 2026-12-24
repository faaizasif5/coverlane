"""Reads a PDF in a separate process, because a tiny file can need minutes and gigabytes.

The process gets the file and nothing else: no database address and no API key.
"""

import os
import subprocess
import sys
from dataclasses import dataclass

from pydantic import ConfigDict, TypeAdapter

from coverlane.application.pdf import PdfProblem, UnsupportedPdfError
from coverlane.domain.document import Document
from coverlane.infrastructure.pdf_picture import draw_page
from coverlane.infrastructure.pdf_text import (
    MAX_BYTES,
    read_pdf,
)

# Sent just before reading the file. A failure after it is the file's fault, not ours.
_READING = b"reading\n"
_COMMAND = [sys.executable, "-m", "coverlane.infrastructure.pdf_process"]
_text = TypeAdapter[Document | PdfProblem](Document | PdfProblem)
_pictures = TypeAdapter[tuple[bytes, ...] | PdfProblem](
    tuple[bytes, ...] | PdfProblem,
    config=ConfigDict(ser_json_bytes="base64", val_json_bytes="base64"),
)


@dataclass(frozen=True)
class PdfLimits:
    # Long, because starting Python takes many seconds on a small host.
    seconds: float = 120
    # Linux only.
    cpu_seconds: int = 15
    memory_bytes: int = 200_000_000


def read_pdf_safely(data: bytes, limits: PdfLimits | None = None) -> Document:
    """Read the PDF's text as numbered lines, or raise UnsupportedPdfError."""
    return _run(_text, data, limits or PdfLimits())


def draw_page_safely(
    data: bytes, page_number: int, limits: PdfLimits | None = None
) -> tuple[bytes, ...]:
    """Draw one page as pictures with private areas covered, or raise UnsupportedPdfError."""
    try:
        return _run(_pictures, data, limits or PdfLimits(), str(page_number))
    except (subprocess.SubprocessError, OSError):
        # The process could not even start. The text was already read, so the check can go on.
        raise UnsupportedPdfError(PdfProblem.TOO_COMPLEX) from None


def _run[T](result: TypeAdapter[T | PdfProblem], data: bytes, limits: PdfLimits, *page: str) -> T:
    if len(data) > MAX_BYTES:
        raise UnsupportedPdfError(PdfProblem.TOO_LARGE)
    try:
        process = subprocess.run(  # noqa: S603
            [*_COMMAND, str(limits.cpu_seconds), str(limits.memory_bytes), *page],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=limits.seconds,
            # Windows cannot start Python without this one.
            env={name: os.environ[name] for name in ("SYSTEMROOT",) if name in os.environ},
            # Pressing Ctrl+C to stop the worker must not also interrupt this process.
            start_new_session=True,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        if (error.stdout or b"").startswith(_READING):
            raise UnsupportedPdfError(PdfProblem.TOO_COMPLEX) from None
        raise
    if process.returncode != 0 and process.stdout.startswith(_READING):
        # At its memory limit, Python can crash without a clear error.
        raise UnsupportedPdfError(PdfProblem.TOO_COMPLEX)
    process.check_returncode()

    answer = result.validate_json(process.stdout.removeprefix(_READING))
    if isinstance(answer, PdfProblem):
        raise UnsupportedPdfError(answer)
    return answer


def _limit_this_process(cpu_seconds: int, memory_bytes: int) -> None:
    if sys.platform != "win32":
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        resource.setrlimit(resource.RLIMIT_AS, (memory_bytes, memory_bytes))


def main() -> None:
    # With a page number, it draws that page. Without one, it reads the text.
    cpu_seconds, memory_bytes, *page = map(int, sys.argv[1:])
    _limit_this_process(cpu_seconds, memory_bytes)
    data = sys.stdin.buffer.read()
    sys.stdout.buffer.write(_READING)
    sys.stdout.buffer.flush()
    try:
        answer = _pictures.dump_json(draw_page(data, *page)) if page else _read_text(data)
    except UnsupportedPdfError as error:
        answer = _text.dump_json(error.problem)
    sys.stdout.buffer.write(answer)


def _read_text(data: bytes) -> bytes:
    return _text.dump_json(read_pdf(data))


if __name__ == "__main__":
    main()
