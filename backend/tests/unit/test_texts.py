from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from coverlane.api.checks import Approval


def approval(**changes: str) -> dict[str, Any]:
    return {
        "decision": "approved",
        "email_draft_id": uuid4(),
        "recipient": "office@example.com",
        "subject": "Subject",
        "body": "Body",
        **changes,
    }


def test_line_breaks_from_a_browser_are_not_an_edit() -> None:
    approved = Approval.model_validate(approval(body="Hello,\r\n\r\n\tone\rtwo\n"))

    assert approved.body == "Hello,\n\n\tone\ntwo\n"


@pytest.mark.parametrize(
    "changes",
    [
        {"recipient": "nobody"},
        {"recipient": "a@example.com, b@example.com"},
        {"recipient": "a@example.com\nBcc: b@example.com"},
        {"subject": " "},
        {"subject": "Hello\nBcc: b@example.com"},
        {"subject": "x" * 999},
        {"body": ""},
        {"body": " \n "},
        {"body": "Hello\0"},
        {"body": "x" * 20_001},
    ],
)
def test_an_email_that_cannot_be_sent_is_refused(changes: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        Approval.model_validate(approval(**changes))
