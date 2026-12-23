"""Limits the live streams of runs. See docs/adr/0017-stream-the-steps-of-a-run.md."""

import time
from collections.abc import Generator
from threading import BoundedSemaphore


class TooManyStreamsError(Exception):
    """Every stream is in use."""


class RunStreams:
    def __init__(
        self,
        *,
        # Each stream uses a thread, and there are 40 for all requests.
        max_streams: int = 10,
        # Vercel's free plan ends a request after five minutes.
        max_seconds: float = 240,
        interval_seconds: float = 1,
    ) -> None:
        self._free = BoundedSemaphore(max_streams)
        self._max_seconds = max_seconds
        self._interval_seconds = interval_seconds

    def reserve(self) -> Generator[None]:
        """Hold one stream for as long as a request lasts."""
        if not self._free.acquire(blocking=False):
            raise TooManyStreamsError
        try:
            yield
        finally:
            self._free.release()

    def ticks(self) -> Generator[None]:
        """Say when to look for changes, until the stream's time is over."""
        end = time.monotonic() + self._max_seconds
        while True:
            yield
            time.sleep(self._interval_seconds)
            if time.monotonic() >= end:
                return
