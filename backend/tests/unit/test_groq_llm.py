"""Runs the real Groq client against a local server. Nothing here calls Groq."""

import json
import time
from collections.abc import Iterator
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from typing import Any

import pytest

from coverlane.application.llm import LlmError, LlmProblem, LlmReply, LlmRequest
from coverlane.infrastructure.groq_llm import GroqLlm
from coverlane.logging import configure_logging

KEY = "gsk-example-key"
REQUEST = LlmRequest("Read it.", "1| Secret Name Roofing", "certificate", {"type": "object"})


class FakeGroq(ThreadingHTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.replies: list[tuple[int, Any]] = []
        self.requests: list[dict[str, Any]] = []
        self.delay_seconds = 0.0
        self.content_type = "application/json"
        self.retry_after: str | None = None

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"


class _Handler(BaseHTTPRequestHandler):
    server: FakeGroq  # pyright: ignore[reportIncompatibleVariableOverride]

    def do_POST(self) -> None:
        body = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.requests.append(json.loads(body))
        time.sleep(self.server.delay_seconds)
        status, reply = self.server.replies.pop(0)
        data = reply.encode() if isinstance(reply, str) else json.dumps(reply).encode()
        try:
            self.send_response(status)
            self.send_header("Content-Type", self.server.content_type)
            self.send_header("Content-Length", str(len(data)))
            if self.server.retry_after is not None:
                self.send_header("Retry-After", self.server.retry_after)
            self.end_headers()
            self.wfile.write(data)
        except ConnectionError:
            pass  # The client gave up, as the timeout test intends.

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def groq() -> Iterator[FakeGroq]:
    server = FakeGroq()
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
    thread.start()
    yield server
    server.shutdown()
    thread.join()
    server.server_close()


@pytest.fixture
def llm(groq: FakeGroq) -> Iterator[GroqLlm]:
    with GroqLlm(KEY, "model-1", base_url=groq.url, timeout_seconds=0.5, max_retries=0) as llm:
        yield llm


def completion(content: str | None, finish_reason: str = "stop") -> dict[str, Any]:
    return {
        "id": "1",
        "object": "chat.completion",
        "created": 1,
        "model": "model-1",
        "choices": [
            {
                "index": 0,
                "finish_reason": finish_reason,
                "message": {"role": "assistant", "content": content},
            }
        ],
        "usage": {"prompt_tokens": 12, "completion_tokens": 3, "total_tokens": 15},
    }


def test_sends_a_strict_schema_and_returns_the_reply(groq: FakeGroq, llm: GroqLlm) -> None:
    groq.replies = [(200, completion("{}"))]

    assert llm.complete(REQUEST) == LlmReply("{}", input_tokens=12, output_tokens=3)

    sent = groq.requests[0]
    assert sent["model"] == "model-1"
    assert sent["messages"] == [
        {"role": "system", "content": "Read it."},
        {"role": "user", "content": "1| Secret Name Roofing"},
    ]
    assert sent["response_format"]["json_schema"] == {
        "name": "certificate",
        "strict": True,
        "schema": {"type": "object"},
    }


def test_sends_pictures_beside_the_text(groq: FakeGroq) -> None:
    groq.replies = [(200, completion("{}"))]
    request = replace(REQUEST, pictures=(b"top", b"bottom"))

    with GroqLlm(KEY, "m", base_url=groq.url, max_output_tokens=950, reasoning="none") as llm:
        llm.complete(request)

    [sent] = groq.requests
    assert sent["messages"][1]["content"] == [
        {"type": "text", "text": "1| Secret Name Roofing"},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,dG9w"}},
        {"type": "image_url", "image_url": {"url": "data:image/png;base64,Ym90dG9t"}},
    ]
    assert (sent["max_completion_tokens"], sent["reasoning_effort"]) == (950, "none")


ERROR = {"error": {"message": "failed on Secret Name Roofing", "type": "x"}}


@pytest.mark.parametrize(
    ("status", "reply", "problem"),
    [
        pytest.param(429, ERROR, LlmProblem.RATE_LIMITED, id="over the limit"),
        pytest.param(413, ERROR, LlmProblem.TOO_LONG, id="too large for the limit"),
        pytest.param(503, ERROR, LlmProblem.UNAVAILABLE, id="overloaded"),
        pytest.param(401, ERROR, LlmProblem.REJECTED, id="wrong key"),
        pytest.param(404, ERROR, LlmProblem.REJECTED, id="model shut down"),
        pytest.param(
            400,
            {"error": {**ERROR["error"], "code": "json_validate_failed"}},
            LlmProblem.INVALID_REPLY,
            id="reply broke the schema",
        ),
        pytest.param(200, completion("{", "length"), LlmProblem.INVALID_REPLY, id="cut short"),
        pytest.param(200, completion(None), LlmProblem.INVALID_REPLY, id="no content"),
        pytest.param(200, {}, LlmProblem.INVALID_REPLY, id="empty"),
        pytest.param(200, [], LlmProblem.UNAVAILABLE, id="wrong shape"),
        pytest.param(
            200,
            {"choices": [{"finish_reason": "stop", "message": None}]},
            LlmProblem.INVALID_REPLY,
            id="no message",
        ),
        pytest.param(200, "<html>", LlmProblem.UNAVAILABLE, id="not JSON"),
    ],
)
def test_failures_are_reported_without_the_document_or_key(
    groq: FakeGroq,
    llm: GroqLlm,
    capsys: pytest.CaptureFixture[str],
    status: int,
    reply: object,
    problem: LlmProblem,
) -> None:
    configure_logging("DEBUG")
    groq.replies = [(status, reply)]

    with pytest.raises(LlmError) as caught:
        llm.complete(REQUEST)

    assert caught.value.problem is problem
    assert str(caught.value) == problem.value
    assert caught.value.__suppress_context__ or caught.value.__context__ is None
    output = capsys.readouterr()
    assert "Secret Name" not in output.out + output.err
    assert KEY not in output.out + output.err


@pytest.mark.parametrize(
    ("retry_after", "problem"),
    [
        ("7", LlmProblem.RATE_LIMITED),
        ("600", LlmProblem.RATE_LIMITED),
        ("601", LlmProblem.QUOTA_USED_UP),
        ("28800.5", LlmProblem.QUOTA_USED_UP),
        ("soon", LlmProblem.RATE_LIMITED),
        ("nan", LlmProblem.RATE_LIMITED),
        (None, LlmProblem.RATE_LIMITED),
    ],
)
def test_a_long_wait_means_the_daily_limit_is_used_up(
    groq: FakeGroq, llm: GroqLlm, retry_after: str | None, problem: LlmProblem
) -> None:
    groq.retry_after = retry_after
    groq.replies = [(429, ERROR)]

    with pytest.raises(LlmError) as caught:
        llm.complete(REQUEST)

    assert caught.value.problem is problem
    assert caught.value.can_retry is (problem is LlmProblem.RATE_LIMITED)


def test_a_web_page_instead_of_a_reply_is_unavailable(groq: FakeGroq, llm: GroqLlm) -> None:
    groq.content_type = "text/html"
    groq.replies = [(200, "<html>")]

    with pytest.raises(LlmError, match="unavailable"):
        llm.complete(REQUEST)


def test_a_slow_reply_times_out(groq: FakeGroq, llm: GroqLlm) -> None:
    groq.delay_seconds = 1
    groq.replies = [(200, completion("{}"))]

    with pytest.raises(LlmError, match="unavailable"):
        llm.complete(REQUEST)


def test_an_unreachable_server_is_unavailable() -> None:
    with (
        GroqLlm(KEY, "model-1", base_url="http://127.0.0.1:9", max_retries=0) as llm,
        pytest.raises(LlmError, match="unavailable"),
    ):
        llm.complete(REQUEST)


def test_a_passing_problem_is_retried(groq: FakeGroq) -> None:
    groq.replies = [(503, ERROR), (200, completion("{}"))]

    with GroqLlm(KEY, "model-1", base_url=groq.url, max_retries=1) as llm:
        assert llm.complete(REQUEST).text == "{}"

    assert len(groq.requests) == 2
