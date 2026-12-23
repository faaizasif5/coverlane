from enum import StrEnum
from typing import Protocol

from coverlane.application.errors import CheckError

# The bucket has the same limit. See docs/adr/0015-certificates-in-supabase-storage.md.
MAX_FILE_BYTES = 4 * 1024 * 1024


class FileProblem(StrEnum):
    MISSING = "file_missing"
    # Its content is not what was uploaded.
    CHANGED = "file_changed"
    # Worth trying again later.
    UNAVAILABLE = "storage_unavailable"


class FileError(CheckError):
    """The certificate's file cannot be used."""

    def __init__(self, problem: FileProblem) -> None:
        super().__init__(problem, can_retry=problem is FileProblem.UNAVAILABLE)


class Storage(Protocol):
    """Every method raises FileError if it fails."""

    def save(self, path: str, data: bytes) -> None:
        """Save a new file. Never replaces an existing one."""
        ...

    def read(self, path: str) -> bytes: ...

    def delete(self, path: str) -> None:
        """Delete the file, if it exists."""
        ...
