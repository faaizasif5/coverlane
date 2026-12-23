from pathlib import Path

from coverlane.application.storage import FileError, FileProblem


class LocalStorage:
    """Reads files from a folder on this computer. Supabase Storage replaces it with uploads."""

    def __init__(self, folder: Path) -> None:
        self._folder = folder.resolve()

    def read(self, path: str) -> bytes:
        file = (self._folder / path).resolve()
        if not file.is_relative_to(self._folder) or not file.is_file():
            raise FileError(FileProblem.MISSING)
        return file.read_bytes()
