"""Calls paid models on OpenRouter, for the trial only (ADR 11). The app uses Groq."""

import json
import time
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from threading import Lock
from types import TracebackType
from typing import Any, Self

import httpx2
from pydantic import BaseModel, Field, SecretStr, ValidationError
from pydantic_settings import BaseSettings, SettingsConfigDict

from coverlane.application.llm import LlmError, LlmProblem, LlmReply, LlmRequest

_URL = "https://openrouter.ai/api/v1/"
# The same as in the app's Groq adapter. Reasoning counts towards it.
_MAX_OUTPUT_TOKENS = 4_000
_MAX_WAIT_SECONDS = 60


class OpenRouterSettings(BaseSettings):
    model_config = SettingsConfigDict(frozen=True, hide_input_in_errors=True)

    openrouter_api_key: SecretStr = Field(min_length=1)


@dataclass(frozen=True)
class PaidModel:
    name: str
    host: str
    # Dollars per million tokens.
    input_price: float
    output_price: float
    # Some hosts refuse a request that sets it.
    temperature: bool


class BudgetError(Exception):
    """The next request could cost more than what is left."""


class _RequestError(Exception):
    def __init__(self, problem: LlmProblem, wait_seconds: float | None = None) -> None:
        super().__init__(problem)
        self.problem = problem
        self.wait_seconds = wait_seconds


class _Error(BaseModel):
    code: int = 500


class _Message(BaseModel):
    content: str | None = None


class _Choice(BaseModel):
    finish_reason: str | None = None
    message: _Message | None = None
    error: _Error | None = None


class _Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost: float | None = None


class _Completion(BaseModel):
    model: str | None = None
    provider: str | None = None
    choices: list[_Choice] = []
    usage: _Usage = _Usage()
    error: _Error | None = None


class _Key(BaseModel):
    usage: float
    limit: float | None
    # How often the limit starts again, if it does.
    limit_reset: str | None


class _KeyReply(BaseModel):
    data: _Key


class KeyLimitError(Exception):
    """The key has no limit, one that resets, or one that is too high."""


class Budget:
    """Keeps all requests together under one limit, in dollars."""

    def __init__(self, limit: float, spent: float = 0) -> None:
        self._limit = limit
        self._lock = Lock()
        self.spent = spent

    def reserve(self, most: float) -> None:
        with self._lock:
            if self.spent + most > self._limit:
                raise BudgetError
            self.spent += most

    def settle(self, reserved: float, cost: float) -> None:
        with self._lock:
            self.spent += cost - reserved


class OpenRouterLlm:
    """Use it as a context manager, which closes its connections."""

    def __init__(
        self,
        api_key: str,
        model: PaidModel,
        budget: Budget,
        *,
        max_retries: int = 5,
        transport: httpx2.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._model = model
        self._budget = budget
        self._max_retries = max_retries
        self._sleep = sleep
        self._client = _client(api_key, transport)
        self.cost = 0.0
        self.served_by: set[str] = set()
        # How often each HTTP error came back, to explain an incomplete trial.
        self.http_errors = Counter[int]()

    def complete(self, request: LlmRequest) -> LlmReply:
        body = self._body(request)
        attempt = 1
        while True:
            try:
                return self._send(body)
            except _RequestError as error:
                passing = error.problem in (LlmProblem.RATE_LIMITED, LlmProblem.UNAVAILABLE)
                if not passing or attempt > self._max_retries:
                    raise LlmError(error.problem) from None
                self._sleep(min(error.wait_seconds or 2**attempt, _MAX_WAIT_SECONDS))
            attempt += 1

    def _send(self, body: bytes) -> LlmReply:
        # A token is at least one byte, so this is more than the request can cost.
        most = (
            len(body) * self._model.input_price + _MAX_OUTPUT_TOKENS * self._model.output_price
        ) / 1_000_000
        self._budget.reserve(most)
        cost = most
        try:
            response = self._client.post("chat/completions", content=body)
            if response.status_code != 200:
                self.http_errors[response.status_code] += 1
                problem = _problem(response.status_code)
                if problem is not LlmProblem.UNAVAILABLE:
                    # Refused requests are not charged. After an outage or a timeout, the host may
                    # still have written a reply.
                    cost = 0
                raise _RequestError(problem, _retry_after(response))
            completion = _Completion.model_validate_json(response.content)
            if completion.usage.cost is not None:
                cost = completion.usage.cost
            self.served_by.add(f"{completion.model} on {completion.provider}")
            return _read(completion)
        except (httpx2.HTTPError, ValidationError):
            # The original error could quote the request or the reply, which hold the document.
            raise _RequestError(LlmProblem.UNAVAILABLE) from None
        finally:
            self._budget.settle(most, cost)
            self.cost += cost

    def _body(self, request: LlmRequest) -> bytes:
        body: dict[str, Any] = {
            "model": self._model.name,
            "messages": [
                {"role": "system", "content": request.instructions},
                {"role": "user", "content": request.content},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": request.schema_name,
                    "strict": True,
                    "schema": request.schema,
                },
            },
            "reasoning": {"effort": "low"},
            "max_tokens": _MAX_OUTPUT_TOKENS,
            "provider": {
                "only": [self._model.host],
                "allow_fallbacks": False,
                "require_parameters": True,
                "data_collection": "deny",
                "zdr": True,
                "max_price": {
                    "prompt": self._model.input_price,
                    "completion": self._model.output_price,
                },
            },
        }
        if self._model.temperature:
            body["temperature"] = 0
        return json.dumps(body).encode()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._client.close()


def spent_by_key(
    api_key: str, limit: float, *, transport: httpx2.BaseTransport | None = None
) -> float:
    """Return the dollars this key has spent so far, including in earlier trials.

    Refuses a key whose own limit is missing, resets, or is above the given one. Two trials at once
    do not know of each other's spending, so only the key's limit stops both.
    """
    with _client(api_key, transport) as client:
        response = client.get("key").raise_for_status()
    key = _KeyReply.model_validate_json(response.content).data
    if key.limit is None or key.limit > limit or key.limit_reset:
        raise KeyLimitError
    return key.usage


def _client(api_key: str, transport: httpx2.BaseTransport | None) -> httpx2.Client:
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    return httpx2.Client(base_url=_URL, headers=headers, timeout=90, transport=transport)


def _read(completion: _Completion) -> LlmReply:
    choice = completion.choices[0] if completion.choices else _Choice()
    # A successful response can still hold an error.
    if error := completion.error or choice.error:
        raise _RequestError(_problem(error.code))
    if choice.finish_reason != "stop" or not choice.message or not choice.message.content:
        raise _RequestError(LlmProblem.INVALID_REPLY)
    return LlmReply(
        choice.message.content,
        input_tokens=completion.usage.prompt_tokens,
        output_tokens=completion.usage.completion_tokens,
    )


def _problem(status: int) -> LlmProblem:
    if status == 413:
        return LlmProblem.TOO_LONG
    if status == 429:
        return LlmProblem.RATE_LIMITED
    if status == 408 or status >= 500:
        return LlmProblem.UNAVAILABLE
    return LlmProblem.REJECTED


def _retry_after(response: httpx2.Response) -> float | None:
    value = response.headers.get("Retry-After", "")
    return float(value) if value.isdigit() else None
