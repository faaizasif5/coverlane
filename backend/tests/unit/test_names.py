import pytest

from coverlane.domain.names import is_same_company


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Example Roofing LLC", "Example Roofing LLC"),
        ("Example Roofing LLC", "EXAMPLE  ROOFING, L.L.C."),
        ("Example Roofing Inc.", "Example Roofing Incorporated"),
        ("Example Roofing Co", "Example Roofing Company"),
        ("Example Roofing Corp.", "Example Roofing Corporation"),
        ("Example Roofing Ltd", "Example Roofing Limited"),
        ("Smith & Sons Inc", "Smith and Sons, Inc."),
        ("Smith&Sons", "Smith and Sons"),
        ("O'Example Roofing", "O\N{RIGHT SINGLE QUOTATION MARK}Example Roofing"),
        ("Tri-State Example", "Tri State Example"),
        ("Example Roofing Co.LLC", "Example Roofing Company, L.L.C."),
        ("Example Roofing Co. of Texas", "Example Roofing Company of Texas"),
        ("Co-op Builders", "Coop Builders"),
        ("Co\N{HYPHEN}op Builders", "Coop Builders"),
        ("A+ Roofing", "A Plus Roofing"),
        ("CAFÉ EXAMPLE", "Cafe\N{COMBINING ACUTE ACCENT} Example"),
    ],
)
def test_the_same_name_written_differently_matches(one: str, other: str) -> None:
    assert is_same_company(one, other)
    assert is_same_company(other, one)


@pytest.mark.parametrize(
    ("one", "other"),
    [
        ("Example Roofing", "Example Roofing LLC"),
        ("Example Roofing Inc.", "Example Roofing LLC"),
        ("Example Roofing", "Example Roofing Supply"),
        ("Example Roofing 1", "Example Roofing 2"),
        ("Example Roofing LLC", "Example Roofing LLC dba Other Name"),
        ("Example Roofing", "Exampel Roofing"),
        ("A+ Roofing LLC", "A Roofing LLC"),
        ("C.O. Example Roofing", "Company Example Roofing"),
        # Nothing is left to compare.
        ("---", "..."),
    ],
)
def test_a_different_name_does_not_match(one: str, other: str) -> None:
    assert not is_same_company(one, other)
    assert not is_same_company(other, one)
