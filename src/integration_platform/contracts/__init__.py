"""Shared contracts: canonical models, custom types and events used by all modules.

Public interface of this module: only names listed in __all__ may be used by other modules.
On step 12 this package becomes a library that every service installs.
"""

from integration_platform.contracts.events import DocumentReceived
from integration_platform.contracts.models import (
    TOLERANCE,
    Counterparty,
    Currency,
    ExternalRef,
    Invoice,
    InvoiceLine,
    MovementType,
    PurchaseOrder,
    SourceSystem,
    StockMovement,
)
from integration_platform.contracts.types import (
    Edrpou,
    Ipn,
    Money,
    Quantity,
    TaxId,
    UaDate,
    UaIban,
    UnitPrice,
    VatRate,
    parse_amount,
    parse_money,
    round_money,
    round_price,
)

__all__ = [
    "TOLERANCE",
    "Counterparty",
    "Currency",
    "DocumentReceived",
    "Edrpou",
    "ExternalRef",
    "Invoice",
    "InvoiceLine",
    "Ipn",
    "Money",
    "MovementType",
    "PurchaseOrder",
    "Quantity",
    "SourceSystem",
    "StockMovement",
    "TaxId",
    "UaDate",
    "UaIban",
    "UnitPrice",
    "VatRate",
    "parse_amount",
    "parse_money",
    "round_money",
    "round_price",
]
