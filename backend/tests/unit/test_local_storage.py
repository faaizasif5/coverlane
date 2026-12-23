from pathlib import Path

import pytest

from coverlane.application.storage import FileError
from coverlane.infrastructure.local_storage import LocalStorage


@pytest.fixture
def storage(tmp_path: Path) -> LocalStorage:
    folder = tmp_path / "files"
    (folder / "samples").mkdir(parents=True)
    (folder / "samples" / "one.pdf").write_bytes(b"content")
    (tmp_path / "private.txt").write_bytes(b"secret")
    return LocalStorage(folder)


def test_a_file_is_read(storage: LocalStorage) -> None:
    assert storage.read("samples/one.pdf") == b"content"


@pytest.mark.parametrize("path", ["samples/two.pdf", "samples", "", "../private.txt"])
def test_anything_else_is_missing(storage: LocalStorage, path: str) -> None:
    with pytest.raises(FileError, match="file_missing"):
        storage.read(path)


def test_an_absolute_path_cannot_leave_the_folder(storage: LocalStorage, tmp_path: Path) -> None:
    with pytest.raises(FileError, match="file_missing"):
        storage.read(str(tmp_path / "private.txt"))
