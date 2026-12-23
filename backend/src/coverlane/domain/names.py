"""Compares company names. Different legal forms are different companies (ADR 12)."""

import re
import unicodedata

_LONG_FORMS = {
    "inc": "incorporated",
    "co": "company",
    "corp": "corporation",
    "ltd": "limited",
}
# A whole word, but not the start of a hyphenated one such as Co-op.
_SHORT_FORM = re.compile(r"(?<!\w)(?:inc|co|corp|ltd)(?![\w\-\N{HYPHEN}])")
_PUNCTUATION_AND_SPACES = re.compile(r"[\W_]+")


def is_same_company(one: str, other: str) -> bool:
    """Ignore capitals, punctuation, spacing and common short forms, but nothing else."""
    tidied = _tidy(one)
    return bool(tidied) and tidied == _tidy(other)


def _tidy(name: str) -> str:
    text = unicodedata.normalize("NFKC", name).casefold()
    # These two are part of a name: A+ Roofing is not A Roofing.
    text = text.replace("&", " and ").replace("+", " plus ")
    text = _SHORT_FORM.sub(lambda match: _LONG_FORMS[match[0]], text)
    return _PUNCTUATION_AND_SPACES.sub("", text)
