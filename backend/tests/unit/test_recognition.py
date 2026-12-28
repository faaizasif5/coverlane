"""A file that is not a certificate is refused before any model is asked about it."""

import random
from pathlib import Path

import pytest

from coverlane.application.recognition import is_certificate
from coverlane.domain.document import Box, Document, Line, Word
from coverlane.infrastructure.pdf_text import read_pdf

CERTIFICATES = Path(__file__).parents[2] / "evals" / "data"

FORM = """\
CERTIFICATE OF LIABILITY INSURANCE DATE (MM/DD/YYYY)
THIS CERTIFICATE IS ISSUED AS A MATTER OF INFORMATION ONLY AND CONFERS NO RIGHTS UPON THE
CERTIFICATE HOLDER. THIS CERTIFICATE DOES NOT AFFIRMATIVELY OR NEGATIVELY AMEND, EXTEND OR ALTER
THE COVERAGE AFFORDED BY THE POLICIES BELOW.
INSURER(S) AFFORDING COVERAGE NAIC #
COVERAGES CERTIFICATE NUMBER: REVISION NUMBER:
THIS IS TO CERTIFY THAT THE POLICIES OF INSURANCE LISTED BELOW HAVE BEEN ISSUED TO THE INSURED
TYPE OF INSURANCE POLICY NUMBER LIMITS
CERTIFICATE HOLDER CANCELLATION
SHOULD ANY OF THE ABOVE DESCRIBED POLICIES BE CANCELLED BEFORE THE EXPIRATION DATE THEREOF
"""
INVOICE = """\
INVOICE 20931
Bill to: Harbor Point Builders LLC
From: Northline Drywall Inc.
Invoice date 11/03/2026, due 12/03/2026
Drywall installation for the second and the third floor $48,200.00
Materials $11,750.00
Total due $59,950.00
Please pay the total amount within 30 days of the date of this invoice.
"""
POLICY = """\
COMMERCIAL GENERAL LIABILITY DECLARATIONS
Policy Number: GL-7702914
Insurer: Meadow Mutual Insurance Company
Named Insured: Northline Drywall Inc.
Policy Period: From 03/01/2026 to 03/01/2027
LIMITS OF INSURANCE
Each Occurrence Limit $1,000,000
General Aggregate Limit $2,000,000
Forms and endorsements of this policy: CG 00 01, CG 20 10
"""
PROPERTY = """\
EVIDENCE OF COMMERCIAL PROPERTY INSURANCE ACORD 28
THIS EVIDENCE IS ISSUED AS A MATTER OF INFORMATION ONLY AND CONFERS NO RIGHTS
Company: Meadow Mutual Insurance Company
Policy number: CP-551820
Location of the premises: 12 Quarry Road
Building coverage $3,000,000 and a deductible of $5,000
"""
# Names several policies and speaks of certificates, but is none.
CONTRACT = """\
12. INSURANCE. The Contractor shall maintain general liability, automobile liability and workers'
compensation insurance at all times during the term of this contract.
The Contractor shall furnish a Certificate of Insurance (ACORD 25) to the Town.
The Town shall be named as the certificate holder and as an additional insured on the policy.
"""


def document(text: str, *, scanned: bool = False) -> Document:
    place = Box(0, 0, 1, 1)
    return Document(
        tuple(
            Line(number, 1, tuple(Word(word, place) for word in line.split()))
            for number, line in enumerate(text.splitlines(), 1)
        ),
        scanned=scanned,
    )


def damaged(text: str, share: float) -> str:
    """Replace a share of the letters, as text recognition does on a bad scan."""
    chance = random.Random(7)  # noqa: S311
    return "".join(
        chance.choice("il1|.,~e") if letter.isalpha() and chance.random() < share else letter
        for letter in text
    )


@pytest.mark.parametrize("scanned", [True, False])
def test_the_standard_form_is_a_certificate(scanned: bool) -> None:
    assert is_certificate(document(FORM, scanned=scanned))


@pytest.mark.parametrize("scanned", [True, False])
@pytest.mark.parametrize("text", [INVOICE, POLICY, PROPERTY, CONTRACT])
def test_another_document_is_not(text: str, scanned: bool) -> None:
    assert not is_certificate(document(text, scanned=scanned))


def test_missing_spaces_do_not_matter() -> None:
    assert is_certificate(document(FORM.replace(" ", "")))


@pytest.mark.parametrize("share", [0.05, 0.15, 0.3, 0.6])
def test_a_damaged_scan_is_never_refused(share: float) -> None:
    """Refusing a real certificate is worse than reading something else."""
    assert is_certificate(document(damaged(FORM, share), scanned=True))


OWN_LAYOUT = """
Insured: Northline Drywall Inc.
Policy number GL-7702914, limit $1,000,000
Policy number AU-1180, limit $1,000,000
Insurance company: Meadow Mutual Insurance Company
"""


@pytest.mark.parametrize("scanned", [True, False])
@pytest.mark.parametrize(
    "title",
    [
        "Certificate of Insurance",
        # Whatever stands at the same height is on the same line.
        "Certificate of Insurance Date: 03/01/2026 Page 1 of 1",
        "Meadow Mutual CERTIFICATE OF LIABILITY INSURANCE",
    ],
)
def test_a_plain_layout_with_the_title_is_a_certificate(title: str, scanned: bool) -> None:
    """Not every insurer uses the standard form."""
    assert is_certificate(document(title + OWN_LAYOUT, scanned=scanned))


@pytest.mark.parametrize("title", ["CERTIFICATE 0F INSURANCE", "CERTlFlCATE OF lNSURANCE"])
def test_a_scan_can_have_mistakes_in_its_title(title: str) -> None:
    assert is_certificate(document(title + OWN_LAYOUT, scanned=True))


@pytest.mark.parametrize("name", ["complete_table", "expired", "sparse"])
def test_our_own_certificates_are_recognized(name: str) -> None:
    assert is_certificate(read_pdf((CERTIFICATES / f"{name}.pdf").read_bytes()))
