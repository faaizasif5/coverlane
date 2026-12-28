from enum import StrEnum

from coverlane.application.errors import CheckError


class PdfProblem(StrEnum):
    TOO_LARGE = "too_large"
    TOO_LONG = "too_long"
    ENCRYPTED = "encrypted"
    SCANNED = "scanned"
    # We can read the labels of a PDF form, but not what was typed into it.
    FILLED_FORM = "filled_form"
    NO_TEXT = "no_text"
    # Reading it would take too much time or memory.
    TOO_COMPLEX = "too_complex"
    UNREADABLE = "unreadable"
    # Readable, but another kind of document.
    NOT_A_CERTIFICATE = "not_a_certificate"


class UnsupportedPdfError(CheckError):
    """We cannot read this file."""

    def __init__(self, problem: PdfProblem) -> None:
        super().__init__(problem, can_retry=False)
        self.problem = problem
