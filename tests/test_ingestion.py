"""Raw → canonical on the shared test data, and the three validation levels."""

import copy
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from tests.conftest import load_json

from integration_platform.contracts import MovementType, SourceSystem, round_money
from integration_platform.ingestion import (
    ErpCounterpartyRaw,
    Outcome,
    StockCsvRowRaw,
    counterparty_from_erp,
    stock_movement_from_csv,
    validate_document,
)

TODAY = date(2026, 12, 28)
ORDERS = load_json("erp_1c/purchase_orders.json")["value"]
VCHASNO = load_json("vchasno/documents.json")["documents"]
REGISTRY = load_json("youcontrol/companies.json")


@pytest.mark.parametrize("order", ORDERS, ids=lambda o: o["Number"])
def test_erp_orders_are_valid(order: dict) -> None:
    result = validate_document(SourceSystem.ERP_1C, order, TODAY)
    assert result.outcome is Outcome.VALIDATED, result.errors
    assert result.document.total == Decimal(order["СумаДокументу"])


def test_erp_prices_with_vat_are_converted() -> None:
    order = validate_document(SourceSystem.ERP_1C, ORDERS[0], TODAY).document
    first = order.lines[0]
    assert (first.price, first.amount, first.vat) == (Decimal("85.00"), Decimal("850.00"), 170)
    assert first.item_code == "00-00000123"

    # a price that does not give the sum of the line, and a zero quantity
    for change, message in (({"Ціна": 999999}, "price"), ({"Кількість": 0}, "quantity")):
        wrong = copy.deepcopy(ORDERS[0])
        wrong["Товари"][0] |= change
        result = validate_document(SourceSystem.ERP_1C, wrong, TODAY)
        assert result.outcome is Outcome.QUARANTINED
        assert message in result.errors[0].message


@pytest.mark.parametrize("price", ["100", "99.99", "0.07"])
def test_erp_prices_with_vat_add_up_for_any_quantity(price: str) -> None:
    """7 × 100 with VAT is 583.33 without VAT: the price 83.333333 must keep its decimals."""
    for quantity in [*range(1, 101), 1_000_000]:
        order = copy.deepcopy(ORDERS[0])
        total = Decimal(price) * quantity
        vat = round_money(total / 6)
        order["Товари"] = order["Товари"][:1]
        line = {"Кількість": quantity, "Ціна": price, "Сума": str(total), "СумаПДВ": str(vat)}
        order["Товари"][0] |= line
        order["СумаДокументу"] = str(total)
        result = validate_document(SourceSystem.ERP_1C, order, TODAY)
        assert result.outcome is Outcome.VALIDATED, (quantity, result.errors)


def test_erp_ambiguous_amount_goes_to_quarantine() -> None:
    order = copy.deepcopy(ORDERS[0])
    order["СумаДокументу"] = "1,200"
    result = validate_document(SourceSystem.ERP_1C, order, TODAY)
    assert result.outcome is Outcome.QUARANTINED
    assert "ambiguous" in result.errors[0].message


@pytest.mark.parametrize("amount", ["1200.00", "120000", 1200.0])
def test_vchasno_amount_must_be_integer_kopecks(amount: str | float) -> None:
    doc = copy.deepcopy(VCHASNO[0]) | {"amount": amount}
    result = validate_document(SourceSystem.VCHASNO, doc, TODAY)
    assert result.outcome is Outcome.QUARANTINED
    assert (result.errors[0].level, result.errors[0].field) == ("schema", "amount")


def test_state_in_source_gives_warnings() -> None:
    order = copy.deepcopy(ORDERS[0]) | {"DeletionMark": True, "Posted": False}
    result = validate_document(SourceSystem.ERP_1C, order, TODAY)
    assert result.outcome is Outcome.VALIDATED
    assert [i.code for i in result.quality] == ["deleted_in_source", "not_posted"]
    doc = copy.deepcopy(VCHASNO[0]) | {"status": "rejected"}
    result = validate_document(SourceSystem.VCHASNO, doc, TODAY, REGISTRY)
    assert [i.code for i in result.quality] == ["rejected_in_source"]


def test_vchasno_kopecks_and_sole_proprietor() -> None:
    results = [validate_document(SourceSystem.VCHASNO, doc, TODAY, REGISTRY) for doc in VCHASNO]
    assert [r.outcome for r in results] == [Outcome.VALIDATED, Outcome.VALIDATED]
    invoice, fop_invoice = (r.document for r in results)
    assert invoice.total == Decimal("1200.00")
    assert invoice.order_number == "ЗП-0042"
    assert fop_invoice.seller.ipn == "3124567896"
    assert fop_invoice.seller.edrpou is None


def test_erp_counterparties() -> None:
    parties = [
        counterparty_from_erp(ErpCounterpartyRaw.model_validate(raw))
        for raw in load_json("erp_1c/counterparties.json")["value"]
    ]
    assert [p.tax_id for p in parties] == ["00123458", "31234562", "3124567896"]
    assert parties[0].iban == "UA653003350000026001234567890"  # spaces removed
    assert parties[0].refs[0].source_system is SourceSystem.ERP_1C


def test_stock_csv_from_excel(testdata: Path) -> None:
    path = testdata / "excel" / "stock_207.csv"
    with path.open(encoding="utf-8-sig", newline="") as file:  # utf-8-sig drops the BOM
        rows = list(csv.DictReader(file, delimiter=";"))
    movements = [
        stock_movement_from_csv(StockCsvRowRaw.model_validate(row), number)
        for number, row in enumerate(rows, start=2)
    ]
    assert movements[2].amount == Decimal("12050.00")  # "12 050,00"
    issued = sum(m.quantity for m in movements if m.movement_type is MovementType.ISSUE)
    assert issued == 15


def test_schema_error_goes_to_quarantine() -> None:
    doc = copy.deepcopy(VCHASNO[0])
    del doc["number"]
    doc["amount"] = "1200,00"  # kopecks must be an integer
    result = validate_document(SourceSystem.VCHASNO, doc, TODAY)
    assert result.outcome is Outcome.QUARANTINED
    assert {(e.level, e.field) for e in result.errors} == {
        ("schema", "number"),
        ("schema", "amount"),
    }


def test_business_error_goes_to_quarantine() -> None:
    doc = copy.deepcopy(VCHASNO[0])
    doc["amount"] = 110000  # header says 1100.00, lines add up to 1200.00
    result = validate_document(SourceSystem.VCHASNO, doc, TODAY)
    assert result.outcome is Outcome.QUARANTINED
    assert result.errors[0].level == "business"
    assert "amount + VAT != total" in result.errors[0].message


def test_unknown_vat_rate_from_erp_goes_to_quarantine() -> None:
    order = copy.deepcopy(ORDERS[0])
    order["Товари"][0]["СтавкаПДВ"] = "ПДВ18"
    result = validate_document(SourceSystem.ERP_1C, order, TODAY)
    assert result.outcome is Outcome.QUARANTINED
    assert "is not a valid VatRate" in result.errors[0].message


def test_quality_issues_do_not_reject() -> None:
    doc = copy.deepcopy(VCHASNO[0])
    doc["date_document"] = "15.01.2027"
    doc["order_ref"] = None
    result = validate_document(SourceSystem.VCHASNO, doc, TODAY)  # no registry data
    assert result.outcome is Outcome.VALIDATED
    assert {i.code for i in result.quality} == {
        "future_date",
        "no_order",
        "vat_payer_not_confirmed",
    }


def test_registry_flags_closed_company() -> None:
    doc = copy.deepcopy(VCHASNO[0])
    doc["owner_edrpou"] = "34123457"  # «Закрита Фірма», status «припинено»
    result = validate_document(SourceSystem.VCHASNO, doc, TODAY, REGISTRY)
    assert {i.code for i in result.quality} >= {"seller_not_active", "vat_payer_not_confirmed"}
