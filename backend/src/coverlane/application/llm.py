import hashlib
import json
from dataclasses import asdict, dataclass
from enum import StrEnum
from typing import Any, Protocol

from coverlane.application.errors import CheckError


@dataclass(frozen=True)
class LlmRequest:
    instructions: str
    # Untrusted. It is sent apart from the instructions, never inside them.
    content: str
    schema_name: str
    schema: dict[str, Any]
    # PNG files, also untrusted. Only some models can read them.
    pictures: tuple[bytes, ...] = ()


def request_key(request: LlmRequest) -> str:
    """Identify a request among saved replies. Any change to it gives another key."""
    parts = asdict(request)
    # Left out if empty, so requests without pictures keep the keys they were saved with.
    if pictures := parts.pop("pictures"):
        parts["pictures"] = [hashlib.sha256(picture).hexdigest() for picture in pictures]
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class LlmReply:
    text: str
    input_tokens: int
    output_tokens: int


class LlmProblem(StrEnum):
    # Worth trying again later.
    UNAVAILABLE = "unavailable"
    RATE_LIMITED = "rate_limited"
    # Worth trying again too, but only after hours, so a person decides when.
    QUOTA_USED_UP = "quota_used_up"
    # The request alone is over the limit, so it can never succeed.
    TOO_LONG = "too_long"
    # The model did not follow the schema, or its reply was cut short.
    INVALID_REPLY = "invalid_reply"
    # The provider refused the request itself, for example because of a wrong key.
    REJECTED = "rejected"
    # A sample was changed in a way that no saved reply fits.
    NOT_SAVED = "not_saved"


_NOT_RETRIED = (
    LlmProblem.QUOTA_USED_UP,
    LlmProblem.TOO_LONG,
    LlmProblem.REJECTED,
    LlmProblem.NOT_SAVED,
)


class LlmError(CheckError):
    """The LLM gave no usable reply."""

    def __init__(self, problem: LlmProblem) -> None:
        super().__init__(problem, can_retry=problem not in _NOT_RETRIED)
        self.problem = problem


class Llm(Protocol):
    def complete(self, request: LlmRequest) -> LlmReply:
        """Return JSON that follows the request's schema, or raise LlmError."""
        ...
