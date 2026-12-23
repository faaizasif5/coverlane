from enum import StrEnum
from typing import Protocol

from coverlane.application.errors import CheckError


class FileProblem(StrEnum):
    MISSING = "file_missing"
    # Its content is not what was uploaded.
    CHANGED = "file_changed"


class FileError(CheckError):
    """The certificate's file cannot be used."""

    def __init__(self, problem: FileProblem) -> None:
        super().__init__(problem, can_retry=False)


class Storage(Protocol):
    def read(self, path: str) -> bytes:
        """Return the file's content, or raise FileError if there is no such file."""
        ...
