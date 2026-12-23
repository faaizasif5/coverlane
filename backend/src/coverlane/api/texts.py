"""Texts that people type, which can end up in an email."""

import re
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

_LINE_BREAK = re.compile(r"\r\n?")

# Control characters could change the meaning of an email or a log line.
_ONE_LINE = r"^[^\x00-\x1f\x7f]+$"

# At least one letter or digit, because some characters that nobody can see count as text.
Name = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, max_length=200, pattern=r"^[^\x00-\x1f\x7f]*\w[^\x00-\x1f\x7f]*$"
    ),
]
# Exactly one address. Only sending an email could show that it exists.
EmailAddress = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        max_length=254,
        pattern=r"^[^\s@,;<>\x00-\x1f\x7f]+@[^\s@,;<>\x00-\x1f\x7f]+\.[^\s@,;<>.\x00-\x1f\x7f]+$",
    ),
]
# The longest line an email may have.
Subject = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=998, pattern=_ONE_LINE),
]
# Tabs and line breaks are the only control characters.
_TEXT = r"[^\x00-\x08\x0b\x0c\x0e-\x1f\x7f]*"
EmailBody = Annotated[
    str,
    StringConstraints(max_length=20_000, pattern=rf"^{_TEXT}[^\s\x00-\x1f\x7f]{_TEXT}$"),
    # Browsers send a line break as two characters, which would make every email look edited.
    AfterValidator(lambda text: _LINE_BREAK.sub("\n", text)),
]
