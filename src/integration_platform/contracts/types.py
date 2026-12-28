"""Custom types for Ukrainian accounting data.

Each type is an ``Annotated`` alias: a plain Python type plus validators. Use them as field
types in any Pydantic model, e.g. ``edrpou: Edrpou``.
"""

import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import StrEnum
from typing import Annotated, Any

from pydantic import BeforeValidator, PlainSerializer

_SPACES = re.compile(r"[\s\u00a0\u202f']")  # spaces, no-break spaces, apostrophe separators
CENT = Decimal("0.01")


# --- Identification codes ------------------------------------------------------------------


def edrpou_check_digit(first7: str) -> int:
    """Control digit of an 8-digit EDRPOU code (official algorithm of the state register)."""
    digits = [int(ch) for ch in first7]
    number = int(first7) * 10
    base = [7, 1, 2, 3, 4, 5, 6] if 30_000_000 <= number <= 60_000_000 else [1, 2, 3, 4, 5, 6, 7]
    for shift in (0, 2):
        total = sum(d * (w + shift) for d, w in zip(digits, base, strict=True)) % 11
        if total < 10:
            return total
    return 0


def _clean_code(value: Any, length: int, name: str) -> str:
    if isinstance(value, int):
        raise ValueError(f"{name} must be a string: as a number it loses leading zeros")
    if not isinstance(value, str):
        raise ValueError(f"{name} must be a string")
    code = _SPACES.sub("", value)
    if not code.isdigit() or len(code) != length:
        raise ValueError(f"{name} must have exactly {length} digits")
    return code


def _validate_edrpou(value: Any) -> str:
    code = _clean_code(value, 8, "EDRPOU")
    if edrpou_check_digit(code[:7]) != int(code[7]):
        raise ValueError("EDRPOU check digit is wrong")
    return code


def _validate_ipn(value: Any) -> str:
    code = _clean_code(value, 10, "IPN")
    weights = [-1, 5, 7, 9, 4, 6, 10, 5, 7]
    check = sum(int(d) * w for d, w in zip(code[:9], weights, strict=True)) % 11 % 10
    if check != int(code[9]):
        raise ValueError("IPN check digit is wrong")
    return code


def _validate_iban(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("IBAN must be a string")
    iban = _SPACES.sub("", value).upper()
    if not re.fullmatch(r"UA\d{27}", iban):
        raise ValueError("Ukrainian IBAN is UA + 27 digits")
    rearranged = iban[4:] + iban[:4]
    if int("".join(str(int(ch, 36)) for ch in rearranged)) % 97 != 1:
        raise ValueError("IBAN checksum is wrong")
    return iban


Edrpou = Annotated[str, BeforeValidator(_validate_edrpou)]
"""Company code: 8 digits as a string, leading zeros kept, check digit verified."""

Ipn = Annotated[str, BeforeValidator(_validate_ipn)]
"""Individual tax number (РНОКПП): 10 digits, check digit verified."""

UaIban = Annotated[str, BeforeValidator(_validate_iban)]
"""Ukrainian IBAN: spaces removed, upper case, mod-97 checksum verified."""


# --- Money ---------------------------------------------------------------------------------


def parse_amount(value: Any) -> Decimal:
    """Parse amounts as Ukrainian systems export them: '1 234,56', '1234.56', 1234.5."""
    if isinstance(value, bool):
        raise ValueError("amount cannot be a boolean")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int):
        return Decimal(value)
    if isinstance(value, float):
        return Decimal(str(value))  # str() avoids 0.1 -> 0.1000000000000000055...
    if not isinstance(value, str):
        raise ValueError("amount must be a number or a string")
    text = _SPACES.sub("", value)
    if "," in text and "." in text:
        raise ValueError("ambiguous amount: both ',' and '.' present")
    try:
        return Decimal(text.replace(",", "."))
    except InvalidOperation:
        raise ValueError(f"not an amount: {value!r}") from None


def _validate_money(value: Any) -> Decimal:
    amount = parse_amount(value)
    if not amount.is_finite():
        raise ValueError("amount must be finite")
    if amount != amount.quantize(CENT):
        raise ValueError("amount has more than 2 decimal places")
    return amount.quantize(CENT)


def _validate_quantity(value: Any) -> Decimal:
    quantity = parse_amount(value)
    if not quantity.is_finite() or quantity <= 0:
        raise ValueError("quantity must be positive")
    return quantity


Money = Annotated[
    Decimal,
    BeforeValidator(_validate_money),
    PlainSerializer(lambda v: f"{v:.2f}", return_type=str, when_used="json"),
]
"""Amount in UAH or another currency: Decimal with exactly 2 decimal places, JSON as string."""

Quantity = Annotated[
    Decimal,
    BeforeValidator(_validate_quantity),
    PlainSerializer(lambda v: str(v), return_type=str, when_used="json"),
]
"""Positive quantity of goods: Decimal, may be fractional (kg, m)."""


def round_money(value: Decimal) -> Decimal:
    """Round to kopecks the way accounting does: half up, not banker's rounding."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


# --- Dates ---------------------------------------------------------------------------------

_DATE_FORMATS = ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y", "%Y%m%d", "%d%m%Y", "%d.%m.%y")


def _validate_date(value: Any) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        raise ValueError("date must be a string or a date")
    text = value.strip()
    if "T" in text:  # ISO datetime from OData or ЕДО: '2026-11-20T00:00:00' or with offset
        return datetime.fromisoformat(text).date()
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"unknown date format: {value!r}")


UaDate = Annotated[date, BeforeValidator(_validate_date)]
"""Date from any of the formats our sources use: 24.11.2026, 2026-11-24, 24112026, ISO datetime."""


# --- VAT -----------------------------------------------------------------------------------


class VatRate(StrEnum):
    """VAT rates of the Tax Code of Ukraine plus 'not a VAT object'."""

    STANDARD = "20"
    REDUCED_14 = "14"
    REDUCED_7 = "7"
    ZERO = "0"
    EXEMPT = "exempt"  # "без ПДВ" / "не об'єкт"

    @property
    def percent(self) -> Decimal:
        return Decimal(0) if self is VatRate.EXEMPT else Decimal(self.value)

    @classmethod
    def _missing_(cls, value: object) -> "VatRate | None":
        """Accept spellings from sources: '20%', 'ПДВ20' (1С), 'без ПДВ'."""
        text = str(value).strip().lower().replace("%", "").replace(" ", "")
        if text in {"безпдв", "необ'єкт"}:
            return cls.EXEMPT
        text = text.removeprefix("пдв")
        return next((member for member in cls if member.value == text), None)
