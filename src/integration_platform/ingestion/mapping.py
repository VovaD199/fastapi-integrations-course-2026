"""Mappers: raw source models → canonical models (level 2 of validation, business rules).

This is the Anti-Corruption Layer: only here do we know that 1С calls a field «КодПоЄДРПОУ» or
that «Вчасно» sends kopecks. Canonical models then check that the numbers add up.
"""

from decimal import Decimal

from integration_platform.contracts import (
    TOLERANCE,
    Counterparty,
    ExternalRef,
    Invoice,
    InvoiceLine,
    MovementType,
    PurchaseOrder,
    SourceSystem,
    StockMovement,
    VatRate,
    parse_amount,
    parse_money,
    round_price,
)
from integration_platform.ingestion.raw import (
    ErpCounterpartyRaw,
    ErpPurchaseOrderRaw,
    StockCsvRowRaw,
    VchasnoDocumentRaw,
)

KOPECKS = Decimal(100)
STOCK_OPERATIONS = {"Надходження": MovementType.RECEIPT, "Списання": MovementType.ISSUE}


def _party(name: str, code: str, **extra: object) -> Counterparty:
    """8 digits is a company (ЄДРПОУ), 10 digits is a sole proprietor (РНОКПП)."""
    code = code.strip()
    id_field = "ipn" if len(code) == 10 else "edrpou"
    return Counterparty.model_validate({"name": name, id_field: code or None, **extra})


def counterparty_from_erp(raw: ErpCounterpartyRaw, ref_key: str | None = None) -> Counterparty:
    """1С keeps both the 12-digit VAT number and a ФОП's 10-digit РНОКПП in the «ІПН» field."""
    tax_number = raw.tax_number.strip()
    is_sole_proprietor = not raw.edrpou.strip() and len(tax_number) == 10
    vat_number = tax_number if len(tax_number) == 12 else None
    key = raw.ref_key or ref_key
    refs = [ExternalRef(source_system=SourceSystem.ERP_1C, external_id=key)] if key else []
    return _party(
        raw.description,
        tax_number if is_sole_proprietor else raw.edrpou,
        vat_number=vat_number,
        vat_payer=raw.vat_payer if raw.vat_payer is not None else vat_number is not None,
        iban=raw.iban or None,
        refs=refs,
    )


def purchase_order_from_erp(raw: ErpPurchaseOrderRaw) -> PurchaseOrder:
    lines = []
    for line in raw.lines:
        amount = parse_money(line.amount)
        vat = parse_money(line.vat)
        quantity = parse_amount(line.quantity)
        if quantity <= 0:  # before any division by it
            raise ValueError(f"line {line.line_number}: quantity must be positive")
        # «Ціна» and «Сума» are both with VAT or both without it, so compare them as sent.
        # 1С rounds the price to kopecks, hence half a kopeck of slack per unit.
        price = parse_amount(line.price)
        if abs(quantity * price - amount) > TOLERANCE + quantity * Decimal("0.005"):
            raise ValueError(
                f"line {line.line_number}: price {price} × {quantity} != {amount} "
                "(a discount in 1С or a mistyped price)"
            )
        if raw.prices_include_vat:  # 1С can keep prices with VAT: take VAT out
            amount -= vat
        lines.append(
            InvoiceLine(
                name=line.nomenclature.description,
                item_code=line.nomenclature.code,
                quantity=quantity,
                unit=line.unit,
                price=round_price(amount / quantity),
                amount=amount,
                vat_rate=VatRate(line.vat_rate),
                vat=vat,
                total=amount + vat,
            )
        )
    amount = sum((line.amount for line in lines), Decimal(0))
    vat = sum((line.vat for line in lines), Decimal(0))
    return PurchaseOrder.model_validate(
        {
            "number": raw.number,
            "order_date": raw.date,
            "supplier": counterparty_from_erp(raw.counterparty, raw.counterparty_key),
            "currency": raw.currency,
            "lines": lines,
            "amount": amount,
            "vat": vat,
            "total": parse_money(raw.total),
            "ref": ExternalRef(source_system=SourceSystem.ERP_1C, external_id=raw.ref_key),
        }
    )


def invoice_from_vchasno(raw: VchasnoDocumentRaw) -> Invoice:
    lines = [
        InvoiceLine(
            name=item.name,
            quantity=parse_amount(item.qty),
            unit=item.unit,
            price=Decimal(item.price) / KOPECKS,
            amount=Decimal(item.sum) / KOPECKS,
            vat_rate=VatRate(item.vat_rate),
            vat=Decimal(item.vat) / KOPECKS,
            total=Decimal(item.sum + item.vat) / KOPECKS,
        )
        for item in raw.items
    ]
    return Invoice.model_validate(
        {
            "number": raw.number,
            "doc_date": raw.date_document,
            "seller": _party(raw.owner_title, raw.owner_edrpou),
            "buyer": _party(raw.recipient_title, raw.recipient_edrpou),
            "currency": raw.currency,
            "lines": lines,
            "amount": sum((line.amount for line in lines), Decimal(0)),
            "vat": sum((line.vat for line in lines), Decimal(0)),
            "total": Decimal(raw.amount) / KOPECKS,
            "order_number": raw.order_ref,
            "ref": ExternalRef(source_system=SourceSystem.VCHASNO, external_id=raw.id),
        }
    )


def stock_movement_from_csv(raw: StockCsvRowRaw, row_number: int) -> StockMovement:
    return StockMovement.model_validate(
        {
            "account": raw.account,
            "movement_date": raw.date,
            "movement_type": STOCK_OPERATIONS.get(raw.operation, raw.operation),
            "item_code": raw.item_code,
            "item_name": raw.item_name,
            "quantity": raw.quantity,
            "unit": raw.unit,
            "amount": raw.amount,
            "document_number": raw.document or None,
            "ref": ExternalRef(source_system=SourceSystem.EXCEL, external_id=f"row-{row_number}"),
        }
    )
