"""One entry point for validation: raw payload in, decision out.

level 1  schema         raw model        → wrong structure → quarantine
level 2  business rules canonical model  → numbers do not add up → quarantine
level 3  data quality   quality checks   → warnings, document is still valid
"""

from collections.abc import Callable
from datetime import date
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ValidationError

from integration_platform.contracts import Invoice, PurchaseOrder, SourceSystem
from integration_platform.ingestion.mapping import invoice_from_vchasno, purchase_order_from_erp
from integration_platform.ingestion.quality import QualityIssue, check_invoice, check_source_state
from integration_platform.ingestion.raw import ErpPurchaseOrderRaw, VchasnoDocumentRaw


class Outcome(StrEnum):
    VALIDATED = "validated"
    QUARANTINED = "quarantined"


class ValidationIssue(BaseModel):
    level: str  # "schema" or "business"
    field: str
    message: str


class ValidationResult(BaseModel):
    outcome: Outcome
    document: Invoice | PurchaseOrder | None = None
    errors: list[ValidationIssue] = []
    quality: list[QualityIssue] = []


PIPELINES: dict[SourceSystem, tuple[type[BaseModel], Callable[[Any], Invoice | PurchaseOrder]]] = {
    SourceSystem.ERP_1C: (ErpPurchaseOrderRaw, purchase_order_from_erp),
    SourceSystem.VCHASNO: (VchasnoDocumentRaw, invoice_from_vchasno),
}


def _issues(exc: ValidationError, level: str) -> list[ValidationIssue]:
    return [
        ValidationIssue(
            level=level,
            field=".".join(str(part) for part in err["loc"]) or "document",
            message=err["msg"],
        )
        for err in exc.errors()
    ]


def validate_document(
    source: SourceSystem,
    payload: dict[str, Any],
    today: date,
    registry: dict[str, dict] | None = None,
) -> ValidationResult:
    raw_model, mapper = PIPELINES[source]
    try:
        raw = raw_model.model_validate(payload)
    except ValidationError as exc:
        return ValidationResult(outcome=Outcome.QUARANTINED, errors=_issues(exc, "schema"))
    try:
        document = mapper(raw)
    except ValidationError as exc:
        return ValidationResult(outcome=Outcome.QUARANTINED, errors=_issues(exc, "business"))
    except (ValueError, ArithmeticError) as exc:  # e.g. unknown VAT rate or zero quantity in 1С
        issue = ValidationIssue(level="business", field="document", message=str(exc))
        return ValidationResult(outcome=Outcome.QUARANTINED, errors=[issue])
    quality = check_source_state(raw)
    if isinstance(document, Invoice):
        quality += check_invoice(document, today, registry)
    return ValidationResult(outcome=Outcome.VALIDATED, document=document, quality=quality)
