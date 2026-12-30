"""Reference tests for the two VAT formulas. Open after tasks 4.3 and 4.4."""

from decimal import Decimal

import pytest

from integration_platform.analytics import vat_included, vat_on_top
from integration_platform.contracts import VatRate


@pytest.mark.parametrize(
    ("amount", "rate", "vat"),
    [
        ("1000.00", "20", "200.00"),
        ("99.99", "20", "20.00"),  # 19.998
        ("1.50", "7", "0.11"),  # 0.105 is exactly half a kopeck
        ("1000.00", "14", "140.00"),
        ("1000.00", "0", "0.00"),
        ("1000.00", "exempt", "0.00"),
    ],
    ids=["20", "20-rounded", "7-half-up", "14", "zero-rate", "exempt"],
)
def test_vat_on_top(amount: str, rate: str, vat: str) -> None:
    assert vat_on_top(Decimal(amount), VatRate(rate)) == Decimal(vat)


@pytest.mark.parametrize(
    ("total", "rate", "vat"),
    [
        ("1200.00", "20", "200.00"),
        ("100.00", "20", "16.67"),  # 16.666...
        ("100.11", "20", "16.69"),  # 16.685 is exactly half a kopeck
        ("1070.00", "7", "70.00"),
        ("1140.00", "14", "140.00"),
        ("1000.00", "0", "0.00"),
        ("1000.00", "exempt", "0.00"),
    ],
    ids=["20", "20-rounded", "20-half-up", "7", "14", "zero-rate", "exempt"],
)
def test_vat_included(total: str, rate: str, vat: str) -> None:
    assert vat_included(Decimal(total), VatRate(rate)) == Decimal(vat)


@pytest.mark.parametrize("rate", list(VatRate))
def test_formulas_agree(rate: VatRate) -> None:
    """Add VAT to an amount, then take it out of the total: the tax must be the same."""
    for kopecks in range(1, 2000):
        amount = Decimal(kopecks) / 100
        vat = vat_on_top(amount, rate)
        assert vat_included(amount + vat, rate) == vat, amount
