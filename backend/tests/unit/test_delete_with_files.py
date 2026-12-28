import psycopg
import pytest

from coverlane.application.deletion import CheckRunningError, delete_with_files


class NoStorage:
    def save(self, path: str, data: bytes) -> None: ...

    def read(self, path: str) -> bytes:
        raise AssertionError

    def delete(self, path: str) -> None: ...


def test_a_deadlock_is_tried_again() -> None:
    """Postgres stops one of two transactions that wait for each other."""
    asked: list[list[str]] = []

    def delete(deleted_files: list[str]) -> list[str]:
        asked.append(list(deleted_files))
        if len(asked) == 2:
            raise psycopg.errors.DeadlockDetected
        return [] if deleted_files else ["a.pdf"]

    delete_with_files(delete, NoStorage())

    assert asked == [[], ["a.pdf"], ["a.pdf"]]


def test_a_deletion_that_never_ends_is_given_up() -> None:
    with pytest.raises(CheckRunningError):
        delete_with_files(lambda _: ["another.pdf"], NoStorage())
