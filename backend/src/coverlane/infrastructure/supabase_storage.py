import json
import time
from types import TracebackType
from typing import Any, NoReturn, Self

import httpx
import structlog

from coverlane.application.storage import MAX_FILE_BYTES, FileError, FileProblem

_BUCKET = "certificates"

_logger = structlog.get_logger(__name__)


class SupabaseStorage:
    """Use it as a context manager, which closes its connections.

    Its key can reach every organization's files, so callers must make each path themselves or
    read it from a row of the current organization (ADR 4).
    """

    def __init__(self, supabase_url: str, secret_key: str, *, timeout_seconds: float = 15) -> None:
        self._timeout_seconds = timeout_seconds
        self._client = httpx.Client(
            base_url=f"{supabase_url}/storage/v1/object/{_BUCKET}/",
            headers={"apikey": secret_key},
            timeout=timeout_seconds,
        )

    def save(self, path: str, data: bytes) -> None:
        self._request("POST", path, content=data, headers={"Content-Type": "application/pdf"})

    def read(self, path: str) -> bytes:
        return self._request("GET", path)

    def delete(self, path: str) -> None:
        try:
            self._request("DELETE", path)
        except FileError as error:
            if error.reason != FileProblem.MISSING:
                raise

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self._client.close()

    def _request(self, method: str, path: str, **options: Any) -> bytes:  # noqa: ANN401
        # The client's own limit is for each step, so a slow reply could still take forever.
        deadline = time.monotonic() + self._timeout_seconds
        body = bytearray()
        try:
            with self._client.stream(method, path, **options) as response:
                for chunk in response.iter_bytes():
                    body += chunk
                    if len(body) > MAX_FILE_BYTES:
                        # No upload is this large.
                        raise FileError(FileProblem.CHANGED)
                    if time.monotonic() > deadline:
                        raise httpx.ReadTimeout("too slow")
        except httpx.HTTPError as error:
            _logger.warning("storage_unreachable", error_type=type(error).__name__)
            raise FileError(FileProblem.UNAVAILABLE) from None
        if not response.is_success:
            _refused(response.status_code, bytes(body))
        return bytes(body)


def _refused(status_code: int, body: bytes) -> NoReturn:
    """Storage uses status 400 for most problems, so only the code in its reply tells them apart."""
    try:
        code = json.loads(body)["code"]
    except (ValueError, KeyError, TypeError):
        code = None
    if code == "NoSuchKey":
        raise FileError(FileProblem.MISSING)
    # A wrong key ends up here too, as "NoSuchBucket".
    _logger.warning("storage_refused", status_code=status_code, code=code)
    raise FileError(FileProblem.UNAVAILABLE)
