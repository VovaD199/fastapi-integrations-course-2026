"""Reference tests for broken «Вчасно» documents. Open after task 4.5."""

import copy
from collections.abc import Callable
from datetime import date
from typing import Any

import pytest
from tests.conftest import load_json

from integration_platform.contracts import SourceSystem
from integration_platform.ingestion import Outcome, ValidationResult, validate_document

TODAY = date(2026, 12, 28)
REGISTRY = load_json("youcontrol/companies.json")


@pytest.fixture
def document() -> dict[str, Any]:
    """A fresh valid invoice for every test, so that one test cannot spoil another."""
    return copy.deepcopy(load_json("vchasno/documents.json")["documents"][0])


def validate(document: dict[str, Any]) -> ValidationResult:
    return validate_document(SourceSystem.VCHASNO, document, TODAY, REGISTRY)


def test_untouched_document_is_valid(document: dict[str, Any]) -> None:
    result = validate(document)
    assert result.outcome is Outcome.VALIDATED
    assert result.quality == []


@pytest.mark.parametrize(
    ("change", "level", "message"),
    [
        (lambda d: d.pop("number"), "schema", "Field required"),
        (lambda d: d.update(amount="1200.00"), "schema", "valid integer"),
        (lambda d: d.update(amount=120001), "business", "document amount + VAT != total"),
        (lambda d: d.update(owner_edrpou="00123456"), "business", "check digit"),
        (lambda d: d.update(owner_edrpou="123458"), "business", "exactly 8 digits"),
        (lambda d: d.update(recipient_edrpou="00123458"), "business", "same company"),
        (lambda d: d.update(date_document="31.11.2026"), "business", "unknown date format"),
        (lambda d: d.update(items=[]), "business", "at least one line"),
        (lambda d: d["items"][0].update(vat=16998), "business", "VAT 169.98 != 170.00"),
        (lambda d: d["items"][0].update(price=8600), "business", "quantity × price != amount"),
        (lambda d: d["items"][0].update(vat_rate="18%"), "business", "not a valid VatRate"),
        (lambda d: d["items"][0].update(qty="0"), "business", "quantity must be positive"),
    ],
    ids=[
        "no-number",
        "amount-as-string",
        "total-off-by-kopeck",
        "check-digit",
        "lost-zeros",
        "self-invoice",
        "no-such-day",
        "no-lines",
        "line-vat",
        "line-price",
        "vat-rate",
        "zero-quantity",
    ],
)
def test_broken_document_goes_to_quarantine(
    document: dict[str, Any], change: Callable[[dict], Any], level: str, message: str
) -> None:
    change(document)
    result = validate(document)
    assert result.outcome is Outcome.QUARANTINED
    assert result.errors[0].level == level
    assert message in result.errors[0].message


@pytest.mark.parametrize(
    ("doc_date", "codes"),
    [("28.12.2026", []), ("29.12.2026", ["future_date"])],
    ids=["today", "tomorrow"],
)
def test_future_date_is_only_a_warning(
    document: dict[str, Any], doc_date: str, codes: list[str]
) -> None:
    document["date_document"] = doc_date
    result = validate(document)
    assert result.outcome is Outcome.VALIDATED
    assert [issue.code for issue in result.quality] == codes
