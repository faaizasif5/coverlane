"""Runs the OpenRouter adapter against a fake server. Nothing here calls OpenRouter."""

import json
from collections.abc import Callable
from contextlib import suppress
from typing import Any

import httpx2
import pytest

from coverlane.application.llm import LlmError, LlmProblem, LlmReply, LlmRequest
from evals.openrouter_llm import (
    Budget,
    BudgetError,
    KeyLimitError,
    OpenRouterLlm,
    PaidModel,
    spent_by_key,
)

KEY = "sk-or-example-key"
REQUEST = LlmRequest("Read it.", "1| Secret Name Roofing", "certificate", {"type": "object"})
MODEL = PaidModel("maker/model-1", "host-1", input_price=1.0, output_price=2.0, temperature=True)
ERROR = {"error": {"message": "failed on Secret Name Roofing", "code": 400}}


class FakeOpenRouter:
    def __init__(self, *replies: httpx2.Response | Exception) -> None:
        self.replies = list(replies)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def completion(
    content: str | None = "{}", finish_reason: str = "stop", **usage: object
) -> dict[str, Any]:
    return {
        "model": "maker/model-1",
        "provider": "Host One",
        "choices": [{"finish_reason": finish_reason, "message": {"content": content}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "cost": 0.001} | usage,
    }


def ok(body: object) -> httpx2.Response:
    return httpx2.Response(200, json=body)


@pytest.fixture
def waits() -> list[float]:
    return []


@pytest.fixture
def connect(waits: list[float]) -> Callable[..., OpenRouterLlm]:
    def connect(
        server: FakeOpenRouter,
        budget: Budget | None = None,
        model: PaidModel = MODEL,
        max_retries: int = 0,
    ) -> OpenRouterLlm:
        return OpenRouterLlm(
            KEY,
            model,
            budget or Budget(1),
            max_retries=max_retries,
            transport=httpx2.MockTransport(server),
            sleep=waits.append,
        )

    return connect


Connect = Callable[..., OpenRouterLlm]


def test_asks_one_host_that_keeps_no_data(connect: Connect) -> None:
    server = FakeOpenRouter(ok(completion()))

    with connect(server) as llm:
        assert llm.complete(REQUEST) == LlmReply("{}", input_tokens=12, output_tokens=3)

    assert llm.cost == 0.001
    assert llm.served_by == {"maker/model-1 on Host One"}
    assert str(server.requests[0].url) == "https://openrouter.ai/api/v1/chat/completions"
    assert server.requests[0].headers["Authorization"] == f"Bearer {KEY}"
    sent = json.loads(server.requests[0].content)
    assert sent["model"] == "maker/model-1"
    assert sent["messages"] == [
        {"role": "system", "content": "Read it."},
        {"role": "user", "content": "1| Secret Name Roofing"},
    ]
    assert sent["response_format"]["json_schema"] == {
        "name": "certificate",
        "strict": True,
        "schema": {"type": "object"},
    }
    assert sent["provider"] == {
        "only": ["host-1"],
        "allow_fallbacks": False,
        "require_parameters": True,
        "data_collection": "deny",
        "zdr": True,
        "max_price": {"prompt": 1.0, "completion": 2.0},
    }
    assert sent["reasoning"] == {"effort": "low"}
    assert sent["temperature"] == 0
    assert sent["max_tokens"] == 4_000


def test_leaves_temperature_out_for_hosts_that_refuse_it(connect: Connect) -> None:
    server = FakeOpenRouter(ok(completion()))
    model = PaidModel("maker/model-1", "host-1", 1.0, 2.0, temperature=False)

    with connect(server, model=model) as llm:
        llm.complete(REQUEST)

    assert "temperature" not in json.loads(server.requests[0].content)


@pytest.mark.parametrize(
    ("reply", "problem"),
    [
        pytest.param(httpx2.Response(429, json=ERROR), LlmProblem.RATE_LIMITED, id="rate limit"),
        pytest.param(httpx2.Response(413, json=ERROR), LlmProblem.TOO_LONG, id="too long"),
        pytest.param(httpx2.Response(502, json=ERROR), LlmProblem.UNAVAILABLE, id="host down"),
        pytest.param(httpx2.Response(401, json=ERROR), LlmProblem.REJECTED, id="wrong key"),
        pytest.param(httpx2.Response(402, json=ERROR), LlmProblem.REJECTED, id="no credits"),
        pytest.param(httpx2.Response(404, json=ERROR), LlmProblem.REJECTED, id="no such host"),
        pytest.param(ok({"error": {"code": 502}}), LlmProblem.UNAVAILABLE, id="error in a 200"),
        pytest.param(
            ok({"choices": [{"error": {"code": 429}}]}),
            LlmProblem.RATE_LIMITED,
            id="error in a choice",
        ),
        pytest.param(ok(completion("{", "length")), LlmProblem.INVALID_REPLY, id="cut short"),
        pytest.param(ok(completion(None)), LlmProblem.INVALID_REPLY, id="no content"),
        pytest.param(ok({}), LlmProblem.INVALID_REPLY, id="empty"),
        pytest.param(ok([]), LlmProblem.UNAVAILABLE, id="wrong shape"),
        pytest.param(httpx2.Response(200, text="<html>"), LlmProblem.UNAVAILABLE, id="not JSON"),
        pytest.param(
            httpx2.ReadTimeout("Secret Name Roofing"), LlmProblem.UNAVAILABLE, id="timeout"
        ),
    ],
)
def test_failures_are_reported_without_the_document_or_key(
    connect: Connect, reply: httpx2.Response | Exception, problem: LlmProblem
) -> None:
    with connect(FakeOpenRouter(reply)) as llm, pytest.raises(LlmError) as caught:
        llm.complete(REQUEST)

    assert caught.value.problem is problem
    assert str(caught.value) == problem.value
    assert caught.value.__suppress_context__ or caught.value.__context__ is None


def test_a_passing_problem_is_retried(connect: Connect, waits: list[float]) -> None:
    server = FakeOpenRouter(
        httpx2.Response(429, json=ERROR, headers={"Retry-After": "7"}),
        httpx2.Response(503, json=ERROR),
        ok(completion()),
    )

    with connect(server, max_retries=2) as llm:
        assert llm.complete(REQUEST).text == "{}"

    assert waits == [7, 4]
    assert llm.http_errors == {429: 1, 503: 1}


def test_a_refused_request_is_not_retried(connect: Connect) -> None:
    server = FakeOpenRouter(httpx2.Response(402, json=ERROR))

    with connect(server, max_retries=2) as llm, pytest.raises(LlmError):
        llm.complete(REQUEST)

    assert len(server.requests) == 1


def test_stops_before_a_request_that_could_pass_the_limit(connect: Connect) -> None:
    server = FakeOpenRouter()

    # A full reply alone could cost 4,000 tokens at $2 per million, which is $0.008.
    with connect(server, Budget(1, spent=0.995)) as llm, pytest.raises(BudgetError):
        llm.complete(REQUEST)

    assert server.requests == []


@pytest.mark.parametrize(
    ("reply", "least", "most"),
    [
        pytest.param(ok(completion(cost=0.002)), 0.002, 0.002, id="reported"),
        pytest.param(ok(completion("{", "length", cost=0.002)), 0.002, 0.002, id="unusable reply"),
        # Without a cost, count the most it could have been.
        pytest.param(ok(completion(cost=None)), 0.008, 0.01, id="not reported"),
        pytest.param(httpx2.ReadTimeout("late"), 0.008, 0.01, id="timeout"),
        pytest.param(ok({"error": {"code": 502}}), 0.008, 0.01, id="error in a 200"),
        # The host may have finished a reply that never reached us.
        pytest.param(httpx2.Response(504, json=ERROR), 0.008, 0.01, id="gateway timeout"),
        pytest.param(httpx2.Response(408, json=ERROR), 0.008, 0.01, id="request timeout"),
        pytest.param(httpx2.Response(429, json=ERROR), 0, 0, id="refused"),
    ],
)
def test_counts_what_each_request_cost(
    connect: Connect, reply: httpx2.Response | Exception, least: float, most: float
) -> None:
    budget = Budget(1)

    with connect(FakeOpenRouter(reply), budget) as llm, suppress(LlmError):
        llm.complete(REQUEST)

    assert least <= budget.spent <= most
    assert llm.cost == pytest.approx(budget.spent)


def test_reads_what_the_key_has_already_spent() -> None:
    server = FakeOpenRouter(ok({"data": {"usage": 0.25, "limit": 1, "limit_reset": None}}))

    assert spent_by_key(KEY, 1, transport=httpx2.MockTransport(server)) == 0.25

    assert str(server.requests[0].url) == "https://openrouter.ai/api/v1/key"


@pytest.mark.parametrize(
    ("limit", "reset"),
    [
        pytest.param(None, None, id="no limit"),
        pytest.param(5, None, id="too high"),
        pytest.param(1, "monthly", id="resets"),
    ],
)
def test_refuses_a_key_that_could_spend_more(limit: int | None, reset: str | None) -> None:
    server = FakeOpenRouter(ok({"data": {"usage": 0, "limit": limit, "limit_reset": reset}}))

    with pytest.raises(KeyLimitError):
        spent_by_key(KEY, 1, transport=httpx2.MockTransport(server))
