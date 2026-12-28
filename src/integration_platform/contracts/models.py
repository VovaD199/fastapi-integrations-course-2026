"""Canonical data model: one internal shape for documents from every source.

Raw models (``ingestion.raw``) describe what a source sends. Mappers turn them into these
canonical models, and from then on the platform works only with canonical data.
"""

from decimal import Decimal
from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from integration_platform.contracts.types import (
    PRICE_STEP,
    Edrpou,
    Ipn,
    Money,
    Quantity,
    UaDate,
    UaIban,
    UnitPrice,
    VatRate,
    round_money,
)

TOLERANCE = Decimal("0.01")  # one kopeck: sources round line by line


class SourceSystem(StrEnum):
    ERP_1C = "erp_1c"
    EXCEL = "excel"
    VCHASNO = "vchasno"
    MEDOC = "medoc"
    YOUCONTROL = "youcontrol"


class Currency(StrEnum):
    UAH = "UAH"
    USD = "USD"
    EUR = "EUR"
    PLN = "PLN"


class CanonicalModel(BaseModel):
    """Base for canonical models: strict about unknown fields, immutable after validation."""

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class ExternalRef(CanonicalModel):
    """Where a record came from: КонтрагентКод, customer_id or partnerRef become this."""

    source_system: SourceSystem
    external_id: str = Field(min_length=1)


class Counterparty(CanonicalModel):
    name: str = Field(min_length=2)
    edrpou: Edrpou | None = None  # legal entity
    ipn: Ipn | None = None  # РНОКПП of a sole proprietor (ФОП), 10 digits
    vat_number: str | None = Field(default=None, pattern=r"^\d{12}$")  # ІПН платника ПДВ
    iban: UaIban | None = None
    vat_payer: bool = False
    refs: tuple[ExternalRef, ...] = ()

    @model_validator(mode="after")
    def has_identification_code(self) -> Self:
        if self.edrpou is None and self.ipn is None:
            raise ValueError("counterparty needs an EDRPOU or an IPN")
        if self.vat_payer and self.vat_number is None:
            raise ValueError("VAT payer must have a 12-digit VAT number")
        return self

    @property
    def tax_id(self) -> str:
        return self.edrpou or self.ipn or ""


class InvoiceLine(CanonicalModel):
    """One line of an invoice or order. All amounts are in the document currency."""

    name: str = Field(min_length=1)
    item_code: str | None = None  # code in the source catalogue, for line-by-line reconciliation
    quantity: Quantity
    unit: str = "шт"
    price: UnitPrice = Field(ge=0, description="price per unit without VAT, up to 6 decimal places")
    amount: Money = Field(ge=0, description="quantity × price, without VAT")
    vat_rate: VatRate = VatRate.STANDARD
    vat: Money = Field(ge=0)
    total: Money = Field(ge=0, description="amount + VAT")

    @model_validator(mode="after")
    def amounts_add_up(self) -> Self:
        price_error = self.quantity * PRICE_STEP / 2  # the price itself is rounded
        if abs(round_money(self.quantity * self.price) - self.amount) > TOLERANCE + price_error:
            raise ValueError(f"line '{self.name}': quantity × price != amount")
        expected_vat = round_money(self.amount * self.vat_rate.percent / 100)
        if abs(expected_vat - self.vat) > TOLERANCE:
            raise ValueError(f"line '{self.name}': VAT {self.vat} != {expected_vat}")
        if self.amount + self.vat != self.total:
            raise ValueError(f"line '{self.name}': amount + VAT != total")
        return self


def _check_totals(lines: tuple[InvoiceLine, ...], amount: Decimal, vat: Decimal, total: Decimal):
    if not lines:
        raise ValueError("document must have at least one line")
    if abs(sum(line.amount for line in lines) - amount) > TOLERANCE:
        raise ValueError("sum of line amounts != document amount")
    if abs(sum(line.vat for line in lines) - vat) > TOLERANCE:
        raise ValueError("sum of line VAT != document VAT")
    if amount + vat != total:
        raise ValueError("document amount + VAT != total")


class Invoice(CanonicalModel):
    """Primary document from ЕДО: рахунок, видаткова накладна, податкова накладна."""

    number: str = Field(min_length=1)
    doc_date: UaDate
    seller: Counterparty
    buyer: Counterparty
    currency: Currency = Currency.UAH
    lines: tuple[InvoiceLine, ...]
    amount: Money = Field(ge=0, description="total without VAT")
    vat: Money = Field(ge=0)
    total: Money = Field(ge=0, description="total with VAT")
    order_number: str | None = None  # link to PurchaseOrder for reconciliation
    ref: ExternalRef

    @model_validator(mode="after")
    def totals_match_lines(self) -> Self:
        _check_totals(self.lines, self.amount, self.vat, self.total)
        if self.seller.tax_id == self.buyer.tax_id:
            raise ValueError("seller and buyer are the same company")
        return self


class PurchaseOrder(CanonicalModel):
    """Order to a supplier from ERP (1С/BAS): what we expect the invoice to contain."""

    number: str = Field(min_length=1)
    order_date: UaDate
    supplier: Counterparty
    currency: Currency = Currency.UAH
    lines: tuple[InvoiceLine, ...]
    amount: Money = Field(ge=0)
    vat: Money = Field(ge=0)
    total: Money = Field(ge=0)
    ref: ExternalRef

    @model_validator(mode="after")
    def totals_match_lines(self) -> Self:
        _check_totals(self.lines, self.amount, self.vat, self.total)
        return self


class MovementType(StrEnum):
    RECEIPT = "receipt"  # Дт 207 — надходження
    ISSUE = "issue"  # Кт 207 — списання


class StockMovement(CanonicalModel):
    """Universal accounting record: movement of inventory on an account (e.g. 207, spare parts)."""

    account: str = Field(pattern=r"^\d{2,4}$", description="account of the chart of accounts")
    movement_date: UaDate
    movement_type: MovementType
    item_code: str = Field(min_length=1)
    item_name: str = Field(min_length=1)
    quantity: Quantity
    unit: str = "шт"
    amount: Money = Field(ge=0, description="cost without VAT")
    document_number: str | None = None
    ref: ExternalRef
