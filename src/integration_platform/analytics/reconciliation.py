"""Reconciliation: does the supplier's invoice match our purchase order?

Both documents are canonical, so their own numbers already add up. Here we only compare them
with each other and list every difference. Nothing is corrected.
"""

from collections import defaultdict
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from integration_platform.contracts import TOLERANCE, Invoice, InvoiceLine, PurchaseOrder


class DiscrepancyKind(StrEnum):
    SUPPLIER = "supplier"
    CURRENCY = "currency"
    MISSING_LINE = "missing_line"  # ordered, but not in the invoice
    EXTRA_LINE = "extra_line"  # in the invoice, but not ordered
    QUANTITY = "quantity"
    AMOUNT = "amount"  # without VAT
    VAT = "vat"


class Discrepancy(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: DiscrepancyKind
    item: str | None = None  # name of the goods; None for the document as a whole
    expected: str | None = None  # from the order
    actual: str | None = None  # from the invoice


Totals = dict[str, dict[DiscrepancyKind, Decimal]]


def _line_key(line: InvoiceLine) -> str:
    """How lines of two documents find each other. «Вчасно» sends no item code, only a name."""
    return line.name


def _totals_by_item(lines: tuple[InvoiceLine, ...]) -> Totals:
    """One item may be split into several lines, so add them up before comparing."""
    totals: Totals = defaultdict(lambda: defaultdict(Decimal))
    for line in lines:
        item = totals[_line_key(line)]
        item[DiscrepancyKind.QUANTITY] += line.quantity
        item[DiscrepancyKind.AMOUNT] += line.amount
        item[DiscrepancyKind.VAT] += line.vat
    return totals


def reconcile(order: PurchaseOrder, invoice: Invoice) -> list[Discrepancy]:
    """Return every difference between an order and an invoice; an empty list is a match."""
    found: list[Discrepancy] = []

    def add(kind: DiscrepancyKind, item: str | None, expected: object, actual: object) -> None:
        found.append(Discrepancy(kind=kind, item=item, expected=str(expected), actual=str(actual)))

    if order.supplier.tax_id != invoice.seller.tax_id:
        add(DiscrepancyKind.SUPPLIER, None, order.supplier.tax_id, invoice.seller.tax_id)
    if order.currency != invoice.currency:
        add(DiscrepancyKind.CURRENCY, None, order.currency, invoice.currency)

    ordered, invoiced = _totals_by_item(order.lines), _totals_by_item(invoice.lines)
    for item in ordered:
        if item not in invoiced:
            found.append(Discrepancy(kind=DiscrepancyKind.MISSING_LINE, item=item))
            continue
        for kind, expected in ordered[item].items():
            actual = invoiced[item][kind]
            allowed = Decimal(0) if kind is DiscrepancyKind.QUANTITY else TOLERANCE
            if abs(actual - expected) > allowed:
                add(kind, item, expected, actual)
    for item in invoiced:
        if item not in ordered:
            found.append(Discrepancy(kind=DiscrepancyKind.EXTRA_LINE, item=item))
    return found
