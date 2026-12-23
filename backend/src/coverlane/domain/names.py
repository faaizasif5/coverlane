"""Compares company names. Different legal forms are different companies (ADR 12)."""

import re
import unicodedata

_LONG_FORMS = {
    "inc": "incorporated",
    "co": "company",
    "corp": "corporation",
    "ltd": "limited",
}
# Dropped without splitting a word, so L.L.C. equals LLC.
_INSIDE_WORDS = re.compile(r"[.'\N{RIGHT SINGLE QUOTATION MARK}]")
_BETWEEN_WORDS = re.compile(r"[\W_]+")


def is_same_company(one: str, other: str) -> bool:
    """Ignore capitals, punctuation, spacing and common short forms, but nothing else."""
    tidied = _tidy(one)
    return bool(tidied) and tidied == _tidy(other)


def _tidy(name: str) -> str:
    text = unicodedata.normalize("NFKC", name).casefold().replace("&", " and ")
    words = _BETWEEN_WORDS.split(_INSIDE_WORDS.sub("", text))
    return "".join(_LONG_FORMS.get(word, word) for word in words)
