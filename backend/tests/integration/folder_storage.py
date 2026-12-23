from pathlib import Path

from coverlane.application.storage import FileError, FileProblem


class FolderStorage:
    """Keeps files in a folder, so tests need no server."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder

    def save(self, path: str, data: bytes) -> None:
        (self._folder / path).write_bytes(data)

    def read(self, path: str) -> bytes:
        file = self._folder / path
        if not file.is_file():
            raise FileError(FileProblem.MISSING)
        return file.read_bytes()

    def delete(self, path: str) -> None:
        (self._folder / path).unlink(missing_ok=True)
