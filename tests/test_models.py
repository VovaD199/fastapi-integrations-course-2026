"""Business rules of canonical models (level 2): numbers must add up."""

from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from integration_platform.contracts import (
    Counterparty,
    ExternalRef,
    Invoice,
    InvoiceLine,
    SourceSystem,
    StockMovement,
)

SELLER = {"name": "ТОВ «Приклад Постач»", "edrpou": "00123458"}
BUYER = {"name": "ТОВ «Інтеграція Плюс»", "edrpou": "41234569"}
REF = {"source_system": "vchasno", "external_id": "vch-1"}


def line(**overrides: Any) -> dict[str, Any]:
    data = {
        "name": "Фільтр масляний",
        "quantity": "10",
        "price": "85.00",
        "amount": "850.00",
        "vat_rate": "20",
        "vat": "170.00",
        "total": "1020.00",
    }
    return data | overrides


def invoice(**overrides: Any) -> dict[str, Any]:
    data = {
        "number": "РН-000125",
        "doc_date": "24.11.2026",
        "seller": SELLER,
        "buyer": BUYER,
        "lines": [line()],
        "amount": "850.00",
        "vat": "170.00",
        "total": "1020.00",
        "ref": REF,
    }
    return data | overrides


def test_valid_invoice() -> None:
    doc = Invoice.model_validate(invoice())
    assert doc.total == Decimal("1020.00")
    assert doc.doc_date.isoformat() == "2026-11-24"
    assert doc.model_dump(mode="json")["total"] == "1020.00"


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"amount": "800.00"}, "quantity × price != amount"),
        ({"vat": "150.00", "total": "1000.00"}, "VAT 150.00 != 170.00"),
        ({"total": "1000.00"}, r"amount \+ VAT != total"),
        ({"vat_rate": "exempt"}, "VAT 170.00 != 0.00"),
        ({"quantity": "0"}, "quantity must be positive"),
        ({"price": "-85.00"}, "greater than or equal to 0"),
    ],
    ids=["qty-price", "vat", "line-total", "exempt-with-vat", "zero-qty", "negative-price"],
)
def test_bad_line(overrides: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        InvoiceLine.model_validate(line(**overrides))


def test_vat_rounding_tolerates_one_kopeck() -> None:
    # 3 × 33.33 = 99.99; 20 % = 19.998 → 20.00, but a source may send 19.99
    InvoiceLine.model_validate(
        line(quantity="3", price="33.33", amount="99.99", vat="19.99", total="119.98")
    )
    # two kopecks are already a mistake, for VAT and for quantity × price alike
    with pytest.raises(ValidationError, match="VAT"):
        InvoiceLine.model_validate(line(vat="170.02", total="1020.02"))
    with pytest.raises(ValidationError, match="quantity × price != amount"):
        InvoiceLine.model_validate(line(amount="850.02", total="1020.02"))


def test_document_totals_tolerate_one_kopeck_only() -> None:
    Invoice.model_validate(invoice(amount="850.01", total="1020.01"))
    Invoice.model_validate(invoice(vat="170.01", total="1020.01"))
    with pytest.raises(ValidationError, match="sum of line amounts"):
        Invoice.model_validate(invoice(amount="850.02", total="1020.02"))
    with pytest.raises(ValidationError, match="sum of line VAT"):
        Invoice.model_validate(invoice(vat="170.02", total="1020.02"))


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"amount": "900.00", "total": "1070.00"}, "sum of line amounts"),
        ({"total": "1200.00"}, "document amount \\+ VAT != total"),
        ({"lines": []}, "at least one line"),
        ({"buyer": SELLER}, "same company"),
        ({"doc_date": "31.11.2026"}, "unknown date format"),
        ({"currency": "RUB"}, "Input should be"),
        ({"comment": "extra field"}, "Extra inputs are not permitted"),
    ],
    ids=["lines-sum", "doc-total", "no-lines", "self-invoice", "bad-date", "currency", "extra"],
)
def test_bad_invoice(overrides: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        Invoice.model_validate(invoice(**overrides))


def test_counterparty_needs_code() -> None:
    with pytest.raises(ValidationError, match="EDRPOU or an IPN"):
        Counterparty(name="Без коду")


def test_vat_payer_needs_vat_number() -> None:
    with pytest.raises(ValidationError, match="12-digit VAT number"):
        Counterparty(name="ТОВ «Приклад Постач»", edrpou="00123458", vat_payer=True)


def test_canonical_models_are_immutable() -> None:
    party = Counterparty.model_validate(SELLER)
    with pytest.raises(ValidationError, match="frozen"):
        party.name = "Інша назва"


def test_stock_movement_account() -> None:
    ref = ExternalRef(source_system=SourceSystem.EXCEL, external_id="row-2")
    data = {
        "movement_date": "24.11.2026",
        "movement_type": "receipt",
        "item_code": "00-00000123",
        "item_name": "Фільтр масляний",
        "quantity": "10",
        "amount": "850,00",
        "ref": ref,
    }
    assert StockMovement(account="207", **data).amount == Decimal("850.00")
    with pytest.raises(ValidationError, match="String should match pattern"):
        StockMovement(account="20.7", **data)
