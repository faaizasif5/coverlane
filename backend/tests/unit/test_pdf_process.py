"""A hostile PDF may only cost its own process, never the worker."""

# reportlab leaves some of its own types incomplete.
# pyright: reportUnknownMemberType=false

import subprocess
import sys
from io import BytesIO

import pytest
from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from coverlane.application.pdf import PdfProblem, UnsupportedPdfError
from coverlane.infrastructure import pdf_process
from coverlane.infrastructure.pdf_process import PdfLimits, read_pdf_safely
from coverlane.infrastructure.pdf_text import (
    MAX_BYTES,
    read_pdf,
)
from evals.certificates import CASES, DATA


def expanding_pdf(characters: int) -> bytes:
    """About 2 KB, because repeated text compresses extremely well."""
    buffer = BytesIO()
    canvas = Canvas(buffer, pageCompression=1)
    text = canvas.beginText(50, 700)
    for _ in range(characters // 20):
        text.textOut("the same words again")
    canvas.drawText(text)
    canvas.save()
    return buffer.getvalue()


def test_a_certificate_reads_the_same_as_without_a_process() -> None:
    data = (DATA / f"{CASES[0].name}.pdf").read_bytes()

    assert read_pdf_safely(data) == read_pdf(data)


def test_a_scan_is_still_known_as_one() -> None:
    buffer = BytesIO()
    canvas = Canvas(buffer)
    canvas.drawInlineImage(Image.new("RGB", (1, 1)), 0, 0, 600, 850)
    for index in range(10):
        canvas.drawString(72, 700 - index * 20, "Text behind a picture")
    canvas.save()

    assert read_pdf_safely(buffer.getvalue()).scanned


def test_a_bad_file_keeps_its_problem() -> None:
    with pytest.raises(UnsupportedPdfError) as error:
        read_pdf_safely(b"not a PDF")

    assert error.value.problem is PdfProblem.UNREADABLE


def test_reading_for_too_long_is_blamed_on_the_file(monkeypatch: pytest.MonkeyPatch) -> None:
    code = "import time; print('reading', flush=True); time.sleep(60)"
    monkeypatch.setattr(pdf_process, "_COMMAND", [sys.executable, "-c", code])
    monkeypatch.setattr(pdf_process, "_READING", b"reading")

    with pytest.raises(UnsupportedPdfError, match="too_complex"):
        read_pdf_safely(b"", PdfLimits(seconds=2))


def test_starting_too_slowly_is_not_blamed_on_the_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        pdf_process, "_COMMAND", [sys.executable, "-c", "import time; time.sleep(60)"]
    )

    with pytest.raises(subprocess.TimeoutExpired):
        read_pdf_safely(b"", PdfLimits(seconds=1))


def test_a_file_that_is_too_large_starts_no_process(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pdf_process, "_COMMAND", ["does-not-exist"])

    with pytest.raises(UnsupportedPdfError, match="too_large"):
        read_pdf_safely(b"x" * (MAX_BYTES + 1))


def test_a_small_file_that_expands_is_stopped_in_time() -> None:
    data = expanding_pdf(500_000)
    assert len(data) < 5_000

    with pytest.raises(UnsupportedPdfError, match="too_complex"):
        read_pdf_safely(data, PdfLimits(seconds=4))


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has no such limits")
@pytest.mark.parametrize(
    "limits", [PdfLimits(memory_bytes=200_000_000, cpu_seconds=60), PdfLimits(cpu_seconds=2)]
)
def test_a_small_file_that_expands_is_stopped_by_the_system(limits: PdfLimits) -> None:
    with pytest.raises(UnsupportedPdfError) as error:
        read_pdf_safely(expanding_pdf(500_000), limits)

    assert error.value.problem is PdfProblem.TOO_COMPLEX


def test_the_process_gets_no_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "secret")
    monkeypatch.setenv("WORKER_DATABASE_URL", "secret")
    monkeypatch.setattr(
        pdf_process,
        "_COMMAND",
        [sys.executable, "-c", "import os, sys; sys.exit('secret' in os.environ.values())"],
    )

    # It printed nothing, so it did not find them. Finding one gives a different error.
    with pytest.raises(ValueError, match="Invalid JSON"):
        read_pdf_safely(b"")


def test_a_crash_while_reading_is_blamed_on_the_file(monkeypatch: pytest.MonkeyPatch) -> None:
    code = "import sys; print('reading', flush=True); sys.exit(1)"
    monkeypatch.setattr(pdf_process, "_COMMAND", [sys.executable, "-c", code])
    monkeypatch.setattr(pdf_process, "_READING", b"reading")

    with pytest.raises(UnsupportedPdfError, match="too_complex"):
        read_pdf_safely(b"")


def test_a_process_that_fails_to_start_is_not_blamed_on_the_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(pdf_process, "_COMMAND", [sys.executable, "-c", "raise SystemExit(1)"])

    with pytest.raises(subprocess.CalledProcessError):
        read_pdf_safely(b"")
