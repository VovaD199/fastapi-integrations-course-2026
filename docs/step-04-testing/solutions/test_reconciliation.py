"""Reference tests for reconciliation. Open after tasks 4.6 and 4.9."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from tests.conftest import load_json

from integration_platform.analytics import Discrepancy, DiscrepancyKind, reconcile, vat_on_top
from integration_platform.contracts import Invoice, PurchaseOrder, SourceSystem, VatRate
from integration_platform.ingestion import validate_document

SUPPLIER = {"name": "ТОВ «Приклад Постач»", "edrpou": "00123458"}
OTHER = {"name": "ТОВ «Тест Деталь»", "edrpou": "31234562"}
BUYER = {"name": "ТОВ «Інтеграція Плюс»", "edrpou": "41234569"}


def line(name: str = "Фільтр масляний", quantity: str = "10", amount: str = "850.00") -> dict:
    """A line whose numbers always add up, so that a test changes only what it is about."""
    net, count = Decimal(amount), Decimal(quantity)
    vat = vat_on_top(net, VatRate.STANDARD)
    price = (net / count).quantize(Decimal("0.000001"))
    return {
        "name": name,
        "quantity": count,
        "price": price,
        "amount": net,
        "vat": vat,
        "total": net + vat,
    }


def totals(lines: list[dict]) -> dict[str, Any]:
    result = {key: sum(item[key] for item in lines) for key in ("amount", "vat", "total")}
    return result | {"lines": lines}


@pytest.fixture
def make_order() -> Callable[..., PurchaseOrder]:
    def make(*lines: dict, **overrides: Any) -> PurchaseOrder:
        data = {
            "number": "ЗП-0042",
            "order_date": "20.11.2026",
            "supplier": SUPPLIER,
            "ref": {"source_system": "erp_1c", "external_id": "order-1"},
        }
        return PurchaseOrder.model_validate(data | totals(list(lines) or [line()]) | overrides)

    return make


@pytest.fixture
def make_invoice() -> Callable[..., Invoice]:
    def make(*lines: dict, **overrides: Any) -> Invoice:
        data = {
            "number": "РН-000125",
            "doc_date": "24.11.2026",
            "seller": SUPPLIER,
            "buyer": BUYER,
            "ref": {"source_system": "vchasno", "external_id": "vch-1"},
        }
        return Invoice.model_validate(data | totals(list(lines) or [line()]) | overrides)

    return make


def test_shared_test_data_matches() -> None:
    """The case of the whole course: ЗП-0042 from 1С and РН-000125 from «Вчасно»."""
    today = date(2026, 12, 28)
    order = load_json("erp_1c/purchase_orders.json")["value"][0]
    invoice = load_json("vchasno/documents.json")["documents"][0]
    assert (
        reconcile(
            validate_document(SourceSystem.ERP_1C, order, today).document,
            validate_document(SourceSystem.VCHASNO, invoice, today).document,
        )
        == []
    )


def test_different_supplier(make_order, make_invoice) -> None:
    assert reconcile(make_order(), make_invoice(seller=OTHER)) == [
        Discrepancy(kind=DiscrepancyKind.SUPPLIER, expected="00123458", actual="31234562")
    ]


def test_different_currency(make_order, make_invoice) -> None:
    assert reconcile(make_order(), make_invoice(currency="EUR")) == [
        Discrepancy(kind=DiscrepancyKind.CURRENCY, expected="UAH", actual="EUR")
    ]


def test_missing_and_extra_lines(make_order, make_invoice) -> None:
    order = make_order(line(), line("Ремінь ГРМ", "1", "150.00"))
    invoice = make_invoice(line(), line("Доставка", "1", "150.00"))
    assert reconcile(order, invoice) == [
        Discrepancy(kind=DiscrepancyKind.MISSING_LINE, item="Ремінь ГРМ"),
        Discrepancy(kind=DiscrepancyKind.EXTRA_LINE, item="Доставка"),
    ]


def test_smaller_delivery(make_order, make_invoice) -> None:
    found = reconcile(make_order(line()), make_invoice(line(quantity="9", amount="765.00")))
    assert [(d.kind, d.expected, d.actual) for d in found] == [
        (DiscrepancyKind.QUANTITY, "10", "9"),
        (DiscrepancyKind.AMOUNT, "850.00", "765.00"),
        (DiscrepancyKind.VAT, "170.00", "153.00"),
    ]


def test_quantity_has_no_tolerance(make_order, make_invoice) -> None:
    order = make_order(line("Мастило, кг", "10.00", "850.00"))
    invoice = make_invoice(line("Мастило, кг", "9.99", "850.00"))
    assert [d.kind for d in reconcile(order, invoice)] == [DiscrepancyKind.QUANTITY]


@pytest.mark.parametrize(
    ("amount", "kinds"),
    [
        ("850.01", []),
        ("849.99", []),
        ("850.02", [DiscrepancyKind.AMOUNT]),
        ("849.98", [DiscrepancyKind.AMOUNT]),
    ],
)
def test_amount_tolerates_one_kopeck(make_order, make_invoice, amount, kinds) -> None:
    found = reconcile(make_order(line()), make_invoice(line(amount=amount)))
    assert [d.kind for d in found] == kinds


def test_item_split_into_two_lines(make_order, make_invoice) -> None:
    order = make_order(line(quantity="10", amount="850.00"))
    invoice = make_invoice(line(quantity="4", amount="340.00"), line(quantity="6", amount="510.00"))
    assert reconcile(order, invoice) == []
