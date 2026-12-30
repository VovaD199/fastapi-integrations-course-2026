"""Custom types against the shared catalogue of dirty values (testdata/dirty/cases.json)."""

from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from pydantic import TypeAdapter, ValidationError
from tests.conftest import load_json

from integration_platform.contracts import (
    Edrpou,
    Ipn,
    Money,
    UaDate,
    UaIban,
    VatRate,
    round_money,
)

CASES = load_json("dirty/cases.json")
ADAPTERS = {
    "edrpou": TypeAdapter(Edrpou),
    "ipn": TypeAdapter(Ipn),
    "iban": TypeAdapter(UaIban),
    "money": TypeAdapter(Money),
    "date": TypeAdapter(UaDate),
    "vat_rate": TypeAdapter(VatRate),
}
EXPECTED = {"money": Decimal, "date": date.fromisoformat}


def _params(valid: bool) -> list[Any]:
    return [
        pytest.param(kind, case, id=f"{kind}-{case['input']!r}")
        for kind in ADAPTERS
        for case in CASES[kind]
        if case["valid"] is valid
    ]


@pytest.mark.parametrize(("kind", "case"), _params(valid=True))
def test_dirty_value_is_cleaned(kind: str, case: dict[str, Any]) -> None:
    value = ADAPTERS[kind].validate_python(case["input"])
    expected = EXPECTED.get(kind, lambda v: v)(case["expected"])
    assert value == expected


@pytest.mark.parametrize(("kind", "case"), _params(valid=False))
def test_bad_value_is_rejected(kind: str, case: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        ADAPTERS[kind].validate_python(case["input"])


def test_money_is_serialized_as_string() -> None:
    assert ADAPTERS["money"].dump_json(Decimal("1200")) == b'"1200.00"'


def test_round_money_is_half_up() -> None:
    """Accounting rounds half a kopeck up; Python's default would give 2.66."""
    assert round_money(Decimal("2.665")) == Decimal("2.67")


def test_float_arithmetic_is_rejected() -> None:
    """0.1 + 0.2 is 0.30000000000000004: money computed in float must not pass silently."""
    with pytest.raises(ValidationError, match="more than 2 decimal places"):
        ADAPTERS["money"].validate_python(0.1 + 0.2)


def test_vat_rate_percent() -> None:
    assert VatRate("ПДВ20").percent == Decimal(20)
    assert VatRate.EXEMPT.percent == Decimal(0)
