"""Tells a certificate of insurance from any other document (ADR 38).

Plain code, so a wrong file costs none of the LLM's daily limit.
"""

import re

from coverlane.domain.document import Document

_TITLES = ("certificateofliabilityinsurance", "certificateofinsurance")
# How many letters may stand beside a title, such as a date or the insurer's name. A sentence of a
# contract has more.
_MAX_BESIDE_TITLE = 25
# What the standard form always prints. A contract that asks for a certificate has fewer of them.
_LABELS = (
    *_TITLES,
    "certificateholder",
    "certificateisissued",
    "certificatenumber",
    "insurersaffordingcoverage",
    "thisistocertify",
    "typeofinsurance",
)
_MIN_LABELS = 3
# For scans, whose letters can be wrong. Short labels would then also match words of a contract.
_SENTENCES = (
    "extendoralterthecoverageaffordedbythepoliciesbelow",
    "insurersaffordingcoverage",
    "shouldanyoftheabovedescribedpoliciesbecancelled",
    "thiscertificateisissuedasamatterofinformationonly",
    "thisistocertifythatthepoliciesofinsurancelistedbelow",
)
_MIN_SENTENCES = 2
# The share of the letters that may be wrong. A title is shorter, so it must fit better.
_MAX_WRONG = 0.3
_MAX_WRONG_IN_TITLE = 0.15

# Long enough that a badly damaged scan has few of them left.
_ORDINARY_WORDS = (
    "agreement amount company contract coverage description insurance invoice limit number payment "
    "policy shall total"
)
# Below this, too much of a scan's text is damaged to say what it is.
_MIN_ORDINARY_WORDS = 5


def is_certificate(document: Document) -> bool:
    """Return False only if the text is clear enough to say so."""
    lines = [_letters(line.text) for line in document.lines]
    if any(_is_title(line, scanned=document.scanned) for line in lines):
        return True
    # Joined, because a label can be spread over two lines, and recognized text often lacks spaces.
    text = "".join(lines)
    if sum(label in text for label in _LABELS) >= _MIN_LABELS:
        return True
    if not document.scanned:
        return False
    if not _is_readable(document):
        return True
    return sum(_has_almost(text, sentence, _MAX_WRONG) for sentence in _SENTENCES) >= _MIN_SENTENCES


def _letters(text: str) -> str:
    return re.sub(r"[^a-z]", "", text.lower())


def _is_title(line: str, *, scanned: bool) -> bool:
    return any(
        len(line) <= len(title) + _MAX_BESIDE_TITLE
        and (title in line or (scanned and _has_almost(line, title, _MAX_WRONG_IN_TITLE)))
        for title in _TITLES
    )


def _has_almost(text: str, sentence: str, max_wrong: float) -> bool:
    """Say whether a part of the text differs from the sentence in only a few letters."""
    allowed = int(len(sentence) * max_wrong)
    # The edit distance from each start of the sentence to the best part of the text ending here.
    distances = list(range(len(sentence) + 1))
    for letter in text:
        diagonal = 0
        for index, expected in enumerate(sentence, 1):
            changed = diagonal + (letter != expected)
            diagonal = distances[index]
            distances[index] = min(changed, diagonal + 1, distances[index - 1] + 1)
        if distances[-1] <= allowed:
            return True
    return False


def _is_readable(document: Document) -> bool:
    ordinary = set(_ORDINARY_WORDS.split())
    words = (_letters(word.text) for line in document.lines for word in line.words)
    return sum(word in ordinary for word in words) >= _MIN_ORDINARY_WORDS
