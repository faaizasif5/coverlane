"""The text of a PDF as numbered lines, with the position of every word."""

from dataclasses import dataclass

# In points. A normal space is about 3, and a character about 4 to 6.
_COLUMN_GAP = 10
_CHARACTER_WIDTH = 4
# The file controls every position, so a far away word must not add endless spaces.
_MAX_COLUMN = 300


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

    @property
    def aligned_text(self) -> str:
        """The text with extra spaces before each column, so columns line up between lines."""
        text = ""
        right = 0.0
        for word in self.words:
            if word.box.left - right > _COLUMN_GAP:
                column = min(round(word.box.left / _CHARACTER_WIDTH), _MAX_COLUMN)
                text += " " * max(column - len(text), 2)
            elif text:
                text += " "
            text += word.text
            right = word.box.right
        return text


@dataclass(frozen=True)
class Document:
    lines: tuple[Line, ...]
    # The text was recognized in a picture, so letters can be wrong.
    scanned: bool = False
    # In points, for each page. Scanners often save pages that are much larger than paper.
    page_widths: tuple[float, ...] = ()
