"""Reads an uploaded PDF, which is the whole body of its request."""

from typing import Annotated

from fastapi import Depends, Request

from coverlane.application.storage import MAX_FILE_BYTES

# PDF readers accept a few other bytes before the header.
_HEADER_WITHIN = 1024


class NotAPdfError(Exception):
    """The body is empty or something other than a PDF."""


class UploadTooLargeError(Exception):
    """The body is larger than a certificate may be."""


async def read_upload(request: Request) -> bytes:
    """Stop reading at the limit, because the stated length can be wrong or missing."""
    data = bytearray()
    async for chunk in request.stream():
        data += chunk
        if len(data) > MAX_FILE_BYTES:
            raise UploadTooLargeError
    if b"%PDF-" not in data[:_HEADER_WITHIN]:
        raise NotAPdfError
    return bytes(data)


UploadedPdf = Annotated[bytes, Depends(read_upload)]

# FastAPI cannot see that UploadedPdf reads the body, so endpoints describe it with this.
UPLOAD_SCHEMA = {
    "requestBody": {
        "required": True,
        "content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}},
    }
}
