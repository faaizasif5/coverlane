from datetime import date

import pytest

from coverlane.domain.certificate import (
    FieldName,
    FieldValue,
    parse_value,
    read_typed_value,
    value_to_text,
)


@pytest.mark.parametrize(
    ("field", "text", "value"),
    [
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "06/30/2027", date(2027, 6, 30)),
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "2027-06-30", date(2027, 6, 30)),
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "Jun 30, 2027", date(2027, 6, 30)),
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "06-30-2027", date(2027, 6, 30)),
        # US order, like with slashes.
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "7-1-2027", date(2027, 7, 1)),
        (FieldName.AUTO_LIABILITY_LIMIT, "$1,000,000", 1_000_000),
        (FieldName.AUTO_LIABILITY_LIMIT, "USD 1,000,000", 1_000_000),
        (FieldName.AUTO_LIABILITY_LIMIT, "500000", 500_000),
        (FieldName.ADDITIONAL_INSURED, "Additional insured: YES", True),
        (FieldName.ADDITIONAL_INSURED, "ADDL INSD N", False),
        (FieldName.INSURED_NAME, " Example  Roofing LLC ", "Example Roofing LLC"),
    ],
)
def test_reads_a_value(field: FieldName, text: str, value: FieldValue) -> None:
    assert parse_value(field, text) == value


@pytest.mark.parametrize(
    ("field", "text"),
    [
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "13/45/2027"),
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "07/01/2026 06/30/2027"),
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "06/30/27"),
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "30-06-2027"),
        (FieldName.AUTO_LIABILITY_LIMIT, "1,00,000"),
        (FieldName.AUTO_LIABILITY_LIMIT, "$1,000,000.50"),
        (FieldName.AUTO_LIABILITY_LIMIT, "$1M"),
        (FieldName.AUTO_LIABILITY_LIMIT, "Statutory"),
        (FieldName.ADDITIONAL_INSURED, "YES NO"),
        (FieldName.ADDITIONAL_INSURED, "Additional insured"),
        (FieldName.INSURED_NAME, "  "),
    ],
)
def test_refuses_to_guess(field: FieldName, text: str) -> None:
    assert parse_value(field, text) is None


@pytest.mark.parametrize(
    ("field", "value"),
    [
        (FieldName.UMBRELLA_EXPIRY_DATE, date(2027, 6, 30)),
        (FieldName.UMBRELLA_LIMIT, 0),
        (FieldName.UMBRELLA_LIMIT, 5_000_000),
        (FieldName.ADDITIONAL_INSURED, True),
        (FieldName.ADDITIONAL_INSURED, False),
        (FieldName.INSURED_NAME, "Señal & Søns, Inc."),
    ],
)
def test_a_typed_value_is_read_as_it_was_written(field: FieldName, value: FieldValue) -> None:
    assert read_typed_value(field, value_to_text(value)) == value


@pytest.mark.parametrize(
    ("field", "text"),
    [
        (FieldName.UMBRELLA_EXPIRY_DATE, "06/30/2027"),
        (FieldName.UMBRELLA_EXPIRY_DATE, "2027-02-30"),
        (FieldName.UMBRELLA_EXPIRY_DATE, "20270630"),
        (FieldName.UMBRELLA_EXPIRY_DATE, "0202-06-30"),
        (FieldName.UMBRELLA_LIMIT, "-1"),
        (FieldName.UMBRELLA_LIMIT, "1,000"),
        (FieldName.UMBRELLA_LIMIT, "10.5"),
        (FieldName.UMBRELLA_LIMIT, "9" * 13),
        (FieldName.UMBRELLA_LIMIT, "9" * 5000),
        (FieldName.ADDITIONAL_INSURED, "maybe"),
        (FieldName.INSURED_NAME, ""),
        (FieldName.INSURED_NAME, "  "),
        (FieldName.INSURED_NAME, "Two\nlines"),
        (FieldName.INSURED_NAME, "\0"),
        (FieldName.INSURED_NAME, "x" * 201),
    ],
)
def test_a_typing_mistake_is_refused(field: FieldName, text: str) -> None:
    assert read_typed_value(field, text) is None
