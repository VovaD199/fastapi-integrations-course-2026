"""Ingestion pipeline: validate, normalize, quarantine and save documents. Built in steps 3 and 8.

Public interface of this module: only names listed in __all__ may be used by other modules.
"""

from integration_platform.ingestion.mapping import (
    counterparty_from_erp,
    invoice_from_vchasno,
    purchase_order_from_erp,
    stock_movement_from_csv,
)
from integration_platform.ingestion.quality import QualityIssue, Severity, check_invoice
from integration_platform.ingestion.raw import (
    ErpCounterpartyRaw,
    ErpPurchaseOrderRaw,
    StockCsvRowRaw,
    VchasnoDocumentRaw,
)
from integration_platform.ingestion.router import router
from integration_platform.ingestion.validation import (
    Outcome,
    ValidationIssue,
    ValidationResult,
    validate_document,
)

__all__ = [
    "ErpCounterpartyRaw",
    "ErpPurchaseOrderRaw",
    "Outcome",
    "QualityIssue",
    "Severity",
    "StockCsvRowRaw",
    "ValidationIssue",
    "ValidationResult",
    "VchasnoDocumentRaw",
    "check_invoice",
    "counterparty_from_erp",
    "invoice_from_vchasno",
    "purchase_order_from_erp",
    "router",
    "stock_movement_from_csv",
    "validate_document",
]
