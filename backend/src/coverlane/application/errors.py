from enum import StrEnum


class CheckError(Exception):
    """A check cannot go on, for a known reason.

    Holds only a fixed code, so unlike other errors it is safe to save and log.
    """

    def __init__(self, reason: StrEnum, *, can_retry: bool) -> None:
        super().__init__(reason.value)
        self.reason = reason.value
        self.can_retry = can_retry
