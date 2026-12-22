from dataclasses import dataclass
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


@dataclass(frozen=True)
class LlmReply:
    text: str
    input_tokens: int
    output_tokens: int


class LlmProblem(StrEnum):
    # Worth trying again later.
    UNAVAILABLE = "unavailable"
    RATE_LIMITED = "rate_limited"
    # The model did not follow the schema, or its reply was cut short.
    INVALID_REPLY = "invalid_reply"
    # The provider refused the request itself, for example because of a wrong key.
    REJECTED = "rejected"


class LlmError(CheckError):
    """The LLM gave no usable reply."""

    def __init__(self, problem: LlmProblem) -> None:
        super().__init__(problem, can_retry=problem is not LlmProblem.REJECTED)
        self.problem = problem


class Llm(Protocol):
    def complete(self, request: LlmRequest) -> LlmReply:
        """Return JSON that follows the request's schema, or raise LlmError."""
        ...
