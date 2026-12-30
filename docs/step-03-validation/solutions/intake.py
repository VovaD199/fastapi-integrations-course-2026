"""Learning example of step 3: document intake in a single file. Run from the project root."""

import json
import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path
from typing import Annotated, Any, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictInt,
    ValidationError,
    model_validator,
)

CENT = Decimal("0.01")
SPACES = re.compile(r"\s")  # \s also matches the no-break space from Excel


# --- Section 3: ЄДРПОУ ---


def check_digit(first7: str) -> int:
    digits = [int(ch) for ch in first7]
    weights = [1, 2, 3, 4, 5, 6, 7]
    if 30_000_000 <= int(first7) * 10 <= 60_000_000:
        weights = [7, 1, 2, 3, 4, 5, 6]
    for shift in (0, 2):
        rest = sum(d * (w + shift) for d, w in zip(digits, weights, strict=True)) % 11
        if rest < 10:
            return rest
    return 0


def validate_edrpou(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError("EDRPOU must be a string: a number loses leading zeros")
    code = SPACES.sub("", value)
    if not re.fullmatch(r"[0-9]{8}", code):
        raise ValueError("EDRPOU must have exactly 8 digits")
    if check_digit(code[:7]) != int(code[7]):
        raise ValueError("EDRPOU check digit is wrong")
    return code


Edrpou = Annotated[str, BeforeValidator(validate_edrpou)]


# --- Section 4: money and dates ---


def parse_money(value: Any) -> Decimal:
    if not isinstance(value, str | int | Decimal) or isinstance(value, bool):
        raise ValueError("money must be a string, an integer or a Decimal")
    text = SPACES.sub("", str(value))
    if isinstance(value, str) and re.search(r"[.,]\d{3,}$", text):
        raise ValueError("ambiguous amount: is '1,000' one or a thousand?")
    try:
        amount = Decimal(text.replace(",", "."))
    except InvalidOperation:
        raise ValueError(f"not an amount: {value!r}") from None
    if not amount.is_finite() or abs(amount) >= 10**15:
        raise ValueError("amount is not finite or too large")
    if amount != round_money(amount):
        raise ValueError("amount has more than 2 decimal places")
    return round_money(amount)


def round_money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def parse_date(value: Any) -> date:
    for pattern in ("%d.%m.%Y", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(value, pattern).date()
        except (TypeError, ValueError):
            continue
    raise ValueError(f"unknown date format: {value!r}")


Money = Annotated[Decimal, BeforeValidator(parse_money)]
UaDate = Annotated[date, BeforeValidator(parse_date)]


# --- Section 5: canonical models, the numbers must add up ---


class Canonical(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Line(Canonical):
    name: str
    quantity: Decimal = Field(gt=0)
    price: Decimal = Field(ge=0)  # without VAT, up to 6 decimal places
    vat_percent: Decimal
    amount: Money  # without VAT
    vat: Money
    total: Money

    @model_validator(mode="after")
    def numbers_add_up(self) -> Self:
        price_error = self.quantity * Decimal("0.0000005")  # the price itself is rounded
        if abs(self.quantity * self.price - self.amount) > CENT + price_error:
            raise ValueError(f"{self.name}: quantity × price != amount")
        expected = round_money(self.amount * self.vat_percent / 100)
        if abs(expected - self.vat) > CENT:
            raise ValueError(f"{self.name}: VAT {self.vat}, expected {expected}")
        if self.amount + self.vat != self.total:
            raise ValueError(f"{self.name}: amount + VAT != total")
        return self


class Document(Canonical):
    number: str = Field(min_length=1)
    doc_date: UaDate
    seller: Edrpou
    lines: tuple[Line, ...] = Field(min_length=1)
    total: Money
    order_number: str | None = None

    @model_validator(mode="after")
    def total_matches_lines(self) -> Self:
        expected = sum(line.total for line in self.lines)
        if expected != self.total:
            raise ValueError(f"document total {self.total}, lines give {expected}")
        return self


# --- Section 6: raw models and mappers ---


class Raw(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class VchasnoLine(Raw):
    name: str
    qty: Decimal
    price: StrictInt
    vat_rate: str
    sum: StrictInt
    vat: StrictInt


class VchasnoDocument(Raw):
    number: str
    date_document: str
    owner_edrpou: str
    amount: StrictInt
    order_ref: str | None = None
    items: list[VchasnoLine]


class ErpItem(Raw):
    description: str = Field(alias="Description")


class ErpLine(Raw):
    item: ErpItem = Field(alias="Номенклатура")
    quantity: Decimal = Field(alias="Кількість", gt=0)
    vat_rate: str = Field(alias="СтавкаПДВ")
    amount: Decimal = Field(alias="Сума")
    vat: Decimal = Field(alias="СумаПДВ")


class ErpSupplier(Raw):
    edrpou: str = Field(alias="КодПоЄДРПОУ")


class ErpOrder(Raw):
    number: str = Field(alias="Number")
    date: str = Field(alias="Date")
    supplier: ErpSupplier = Field(alias="Контрагент")
    with_vat: bool = Field(alias="СумаВключаєПДВ")
    total: Decimal = Field(alias="СумаДокументу")
    lines: list[ErpLine] = Field(alias="Товари")


VAT_PERCENT = {"20%": Decimal(20), "ПДВ20": Decimal(20)}


def vat_percent(rate: str) -> Decimal:
    if rate not in VAT_PERCENT:
        raise ValueError(f"unknown VAT rate: {rate!r}")
    return VAT_PERCENT[rate]


def from_vchasno(raw: VchasnoDocument) -> Document:
    lines = [
        Line(
            name=item.name,
            quantity=item.qty,
            price=Decimal(item.price) / 100,
            vat_percent=vat_percent(item.vat_rate),
            amount=Decimal(item.sum) / 100,
            vat=Decimal(item.vat) / 100,
            total=Decimal(item.sum + item.vat) / 100,
        )
        for item in raw.items
    ]
    return Document(
        number=raw.number,
        doc_date=raw.date_document,
        seller=raw.owner_edrpou,
        lines=lines,
        total=Decimal(raw.amount) / 100,
        order_number=raw.order_ref,
    )


def from_erp(raw: ErpOrder) -> Document:
    lines = []
    for line in raw.lines:
        amount = line.amount - line.vat if raw.with_vat else line.amount
        lines.append(
            Line(
                name=line.item.description,
                quantity=line.quantity,
                price=(amount / line.quantity).quantize(Decimal("0.000001")),
                vat_percent=vat_percent(line.vat_rate),
                amount=amount,
                vat=line.vat,
                total=amount + line.vat,
            )
        )
    return Document(
        number=raw.number,
        doc_date=raw.date,
        seller=raw.supplier.edrpou,
        lines=lines,
        total=raw.total,
    )


# --- Section 7: one decision for every document ---

SOURCES = {"vchasno": (VchasnoDocument, from_vchasno), "erp": (ErpOrder, from_erp)}


class Result(BaseModel):
    outcome: str
    document: Document | None = None
    errors: list[str] = []
    warnings: list[str] = []


def quarantine(level: str, exc: Exception) -> Result:
    if not isinstance(exc, ValidationError):
        return Result(outcome="quarantined", errors=[f"{level}: {exc}"])
    errors = []
    for error in exc.errors():
        field = ".".join(str(part) for part in error["loc"]) or "document"
        errors.append(f"{level}: {field}: {error['msg']}")
    return Result(outcome="quarantined", errors=errors)


def check(source: str, payload: dict, today: date) -> Result:
    raw_model, mapper = SOURCES[source]
    try:
        raw = raw_model.model_validate(payload)
    except ValidationError as exc:
        return quarantine("schema", exc)
    try:
        document = mapper(raw)
    except (ValueError, ArithmeticError) as exc:  # ValidationError is a ValueError too
        return quarantine("business", exc)
    warnings = []
    if document.doc_date > today:
        warnings.append("future_date")
    if source == "vchasno" and document.order_number is None:
        warnings.append("no_order")
    return Result(outcome="validated", document=document, warnings=warnings)


if __name__ == "__main__":
    invoice = json.loads(Path("testdata/vchasno/documents.json").read_text("utf-8"))["documents"][0]
    order = json.loads(Path("testdata/erp_1c/purchase_orders.json").read_text("utf-8"))["value"][0]
    today = date(2026, 12, 28)

    good = check("vchasno", invoice, today)
    expected = check("erp", order, today)
    print(good.outcome, good.document.number, good.document.total)
    print(expected.outcome, expected.document.number, expected.document.total)
    print("order and invoice match:", good.document.total == expected.document.total)

    del invoice["number"]
    print(check("vchasno", invoice, today).errors)
    invoice |= {"number": "РН-000125", "amount": 110000}
    print(check("vchasno", invoice, today).errors)
    invoice |= {"amount": 120000, "date_document": "15.01.2027", "order_ref": None}
    print(check("vchasno", invoice, today).warnings)
