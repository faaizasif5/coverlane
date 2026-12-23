from collections.abc import Callable, Iterator

import pytest

from coverlane.application.storage import MAX_FILE_BYTES, FileError, Storage
from coverlane.infrastructure.supabase_storage import SupabaseStorage
from coverlane.logging import configure_logging
from tests.storage_server import SECRET_KEY, StorageServer, storage_server

PATH = "0f1e/one.pdf"

Use = Callable[[Storage], object]


def save(storage: Storage) -> None:
    storage.save(PATH, b"%PDF")


def read(storage: Storage) -> None:
    storage.read(PATH)


def delete(storage: Storage) -> None:
    storage.delete(PATH)


every_operation = pytest.mark.parametrize("use", [save, read, delete])


@pytest.fixture
def server() -> Iterator[StorageServer]:
    with storage_server() as server:
        yield server


@pytest.fixture
def storage(server: StorageServer) -> Iterator[SupabaseStorage]:
    with SupabaseStorage(server.url, SECRET_KEY, timeout_seconds=0.5) as storage:
        yield storage


def test_a_saved_file_can_be_read_until_it_is_deleted(storage: SupabaseStorage) -> None:
    storage.save(PATH, b"%PDF content")

    assert storage.read(PATH) == b"%PDF content"

    storage.delete(PATH)
    with pytest.raises(FileError, match="file_missing") as error:
        storage.read(PATH)
    assert not error.value.can_retry


def test_a_file_is_never_replaced(server: StorageServer, storage: SupabaseStorage) -> None:
    storage.save(PATH, b"first")

    with pytest.raises(FileError):
        storage.save(PATH, b"second")

    assert server.files == {PATH: b"first"}


def test_deleting_a_missing_file_is_fine(storage: SupabaseStorage) -> None:
    storage.delete(PATH)


@every_operation
def test_a_server_error_can_be_retried(
    server: StorageServer, storage: SupabaseStorage, use: Use
) -> None:
    server.broken = {"POST", "GET", "DELETE"}

    with pytest.raises(FileError, match="storage_unavailable") as error:
        use(storage)

    assert error.value.can_retry


@every_operation
def test_a_slow_server_is_given_up_on(
    server: StorageServer, storage: SupabaseStorage, use: Use
) -> None:
    server.answers.clear()

    with pytest.raises(FileError, match="storage_unavailable"):
        use(storage)


@every_operation
def test_an_unreachable_server_can_be_retried(use: Use) -> None:
    with (
        SupabaseStorage("http://127.0.0.1:9", SECRET_KEY, timeout_seconds=0.5) as storage,
        pytest.raises(FileError, match="storage_unavailable"),
    ):
        use(storage)


@every_operation
def test_a_wrong_key_is_logged_and_is_not_a_missing_file(
    server: StorageServer, use: Use, capsys: pytest.CaptureFixture[str]
) -> None:
    configure_logging("INFO")
    server.files[PATH] = b"%PDF"

    with (
        SupabaseStorage(server.url, "sb_secret_wrong") as storage,
        pytest.raises(FileError, match="storage_unavailable"),
    ):
        use(storage)

    logs = capsys.readouterr().out
    assert "NoSuchBucket" in logs
    assert "sb_secret_wrong" not in logs


def test_a_file_that_is_larger_than_any_upload_is_not_read_fully(
    server: StorageServer, storage: SupabaseStorage
) -> None:
    server.files[PATH] = b"x" * (MAX_FILE_BYTES + 1)

    with pytest.raises(FileError, match="file_changed"):
        storage.read(PATH)
