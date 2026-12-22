from datetime import timedelta

import pytest

from coverlane.application.jobs import retry_delay


@pytest.mark.parametrize(
    ("attempt", "seconds"), [(1, 5), (2, 10), (3, 20), (4, 40), (7, 300), (1_000, 300)]
)
def test_the_wait_doubles_up_to_five_minutes(attempt: int, seconds: int) -> None:
    assert retry_delay(attempt) == timedelta(seconds=seconds)
