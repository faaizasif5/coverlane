from coverlane.domain.document import Box, Line, Word


def line(*words: tuple[float, float, str]) -> Line:
    return Line(1, 1, tuple(Word(text, Box(left, 0, right, 9)) for left, right, text in words))


def test_columns_stay_aligned_between_lines() -> None:
    heading = line((40, 60, "AUTO"), (320, 380, "UMBRELLA"))
    both = line((40, 60, "To:"), (63, 90, "2027"), (320, 335, "To:"), (338, 360, "2028"))
    second_only = line((320, 335, "Limit"))

    column = heading.aligned_text.index("UMBRELLA")

    assert both.aligned_text.index("To: 2028") == column
    assert second_only.aligned_text.index("Limit") == column
    assert "To: 2027 " in both.aligned_text


def test_a_far_away_word_does_not_use_much_memory() -> None:
    assert len(line((40e9, 40e9 + 10, "far")).aligned_text) < 1_000


def test_long_text_never_runs_into_the_next_column() -> None:
    crowded = line((0, 100, "x" * 60), (120, 130, "next"))

    assert crowded.aligned_text == "x" * 60 + "  next"
