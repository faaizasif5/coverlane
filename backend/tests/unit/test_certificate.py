from datetime import date

import pytest

from coverlane.domain.certificate import FieldName, FieldValue, parse_value


@pytest.mark.parametrize(
    ("field", "text", "value"),
    [
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "06/30/2027", date(2027, 6, 30)),
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "2027-06-30", date(2027, 6, 30)),
        (FieldName.GENERAL_LIABILITY_EXPIRY_DATE, "Jun 30, 2027", date(2027, 6, 30)),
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
