from base64 import b64encode
from types import TracebackType
from typing import Literal, Self

import groq
from groq.types.chat import ChatCompletion, ChatCompletionContentPartParam

from coverlane.application.llm import LlmError, LlmProblem, LlmReply, LlmRequest

_TOO_LARGE_FOR_LIMIT = 413
# Groq does not say which limit was reached. Those per minute never take this long.
_LONGEST_SHORT_WAIT_SECONDS = 600


class GroqLlm:
    """Use it as a context manager, which closes its connections."""

    def __init__(
        self,
        api_key: str,
        model: str,
        *,
        base_url: str | None = None,
        timeout_seconds: float = 30,
        max_retries: int = 2,
        # Enough for every field with some reasoning. Groq counts it towards the limit per minute.
        max_output_tokens: int = 4_000,
        reasoning: Literal["none", "low"] = "low",
    ) -> None:
        self._model = model
        self._max_output_tokens = max_output_tokens
        self._reasoning: Literal["none", "low"] = reasoning
        # The client waits between retries for as long as Groq asks, up to a minute.
        self._client = groq.Groq(
            api_key=api_key, base_url=base_url, timeout=timeout_seconds, max_retries=max_retries
        )

    def complete(self, request: LlmRequest) -> LlmReply:
        try:
            completion = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": request.instructions},
                    {"role": "user", "content": _content(request)},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": request.schema_name,
                        "strict": True,
                        "schema": request.schema,
                    },
                },
                reasoning_effort=self._reasoning,
                temperature=0,
                max_completion_tokens=self._max_output_tokens,
            )
        except groq.GroqError as error:
            # The original error can quote the request, which holds the document.
            raise LlmError(_problem(error)) from None
        except ValueError:
            # The client does not wrap a reply that is not JSON.
            raise LlmError(LlmProblem.UNAVAILABLE) from None

        return _read(completion)

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._client.close()


def _content(request: LlmRequest) -> str | list[ChatCompletionContentPartParam]:
    if not request.pictures:
        return request.content
    text: ChatCompletionContentPartParam = {"type": "text", "text": request.content}
    return [
        text,
        *(
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/png;base64,{b64encode(picture).decode()}"},
            }
            for picture in request.pictures
        ),
    ]


def _read(completion: object) -> LlmReply:
    # The client returns other shapes unchecked, for example a proxy's web page as text.
    if not isinstance(completion, ChatCompletion):
        raise LlmError(LlmProblem.UNAVAILABLE)
    choice = completion.choices[0] if completion.choices else None
    if not choice or choice.finish_reason != "stop":
        raise LlmError(LlmProblem.INVALID_REPLY)
    if not choice.message or not choice.message.content:
        raise LlmError(LlmProblem.INVALID_REPLY)
    usage = completion.usage
    return LlmReply(
        choice.message.content,
        input_tokens=usage.prompt_tokens if usage else 0,
        output_tokens=usage.completion_tokens if usage else 0,
    )


def _problem(error: groq.GroqError) -> LlmProblem:
    if not isinstance(error, groq.APIStatusError):
        return LlmProblem.UNAVAILABLE
    if error.status_code == _TOO_LARGE_FOR_LIMIT:
        return LlmProblem.TOO_LONG
    if error.status_code == 429:
        return LlmProblem.QUOTA_USED_UP if _must_wait_long(error) else LlmProblem.RATE_LIMITED
    if error.status_code >= 500:
        return LlmProblem.UNAVAILABLE
    if "json_validate_failed" in str(error.body):
        return LlmProblem.INVALID_REPLY
    return LlmProblem.REJECTED


def _must_wait_long(error: groq.APIStatusError) -> bool:
    try:
        return float(error.response.headers["retry-after"]) > _LONGEST_SHORT_WAIT_SECONDS
    except (KeyError, ValueError):
        return False
