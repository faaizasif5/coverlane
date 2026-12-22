"""The text of a PDF as numbered lines, with the position of every word."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Box:
    """An area of a page, in points from its top left corner."""

    left: float
    top: float
    right: float
    bottom: float


@dataclass(frozen=True)
class Word:
    text: str
    box: Box


@dataclass(frozen=True)
class Line:
    """Numbered from 1 across the whole document."""

    number: int
    page: int
    words: tuple[Word, ...]

    @property
    def text(self) -> str:
        return " ".join(word.text for word in self.words)


@dataclass(frozen=True)
class Document:
    lines: tuple[Line, ...]
