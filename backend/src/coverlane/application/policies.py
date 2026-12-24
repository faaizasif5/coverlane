"""Finds which policies a text names."""

import re

# By the start of the policy's field names.
_POLICIES = {
    "general_liability_": re.compile(
        r"\b(?:gen(?:eral)?\.? liab(?:ility)?|c?gl|gen(?:eral)?\.? agg\w*)\b", re.I
    ),
    "auto_liability_": re.compile(r"\b(?:autos?|automobiles?|vehicles?)\b", re.I),
    "workers_compensation_": re.compile(
        r"\b(?:work(?:er|m[ae]n)?['’]?s?['’]?[ -]{0,2}comp(?:ensation)?|w/?c)\b",  # noqa: RUF001
        re.I,
    ),
    "umbrella_": re.compile(r"\bumb(?:rella)?\b", re.I),
}

POLICIES = tuple(_POLICIES)


def policies_named(text: str) -> frozenset[str]:
    """Return the start of the field names of each policy the text names."""
    return frozenset(prefix for prefix, name in _POLICIES.items() if name.search(text))
