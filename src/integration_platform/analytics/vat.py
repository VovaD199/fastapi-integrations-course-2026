"""Two VAT formulas of Ukrainian accounting. Both return the tax, rounded to kopecks half up."""

from decimal import Decimal

from integration_platform.contracts import VatRate, round_money


def vat_on_top(amount: Decimal, rate: VatRate) -> Decimal:
    """VAT to add to an amount without VAT: 1000.00 at 20 % gives 200.00."""
    return round_money(amount * rate.percent / 100)


def vat_included(total: Decimal, rate: VatRate) -> Decimal:
    """VAT that is already inside a total with VAT: 1200.00 at 20 % gives 200.00."""
    return round_money(total * rate.percent / (100 + rate.percent))
