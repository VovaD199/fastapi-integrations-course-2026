"""Data quality checks (level 3 of validation).

The document is valid, but something about it deserves a human look. Quality issues never
reject a document: they are warnings stored next to it and shown in reports.
"""

from datetime import date, timedelta
from enum import StrEnum

from pydantic import BaseModel

from integration_platform.contracts import Invoice, VatRate
from integration_platform.ingestion.raw import ErpPurchaseOrderRaw, RawModel, VchasnoDocumentRaw

MAX_DOCUMENT_AGE = timedelta(days=1095)  # 3 years: the usual limit for tax audits


class Severity(StrEnum):
    INFO = "info"
    WARNING = "warning"


class QualityIssue(BaseModel):
    code: str
    message: str
    severity: Severity = Severity.WARNING


def check_source_state(raw: RawModel) -> list[QualityIssue]:
    """Return issues about the state of the document in its source, e.g. deleted in 1С."""
    issues: list[QualityIssue] = []
    if isinstance(raw, ErpPurchaseOrderRaw):
        if raw.deletion_mark:
            issues.append(
                QualityIssue(code="deleted_in_source", message="Marked for deletion in 1С")
            )
        if not raw.posted:
            issues.append(QualityIssue(code="not_posted", message="Not posted in 1С"))
    if isinstance(raw, VchasnoDocumentRaw) and raw.status == "rejected":
        issues.append(QualityIssue(code="rejected_in_source", message="Rejected in «Вчасно»"))
    return issues


def check_invoice(
    invoice: Invoice, today: date, registry: dict[str, dict] | None = None
) -> list[QualityIssue]:
    """Return quality issues of a valid invoice. ``registry`` is YouControl data by EDRPOU."""
    issues: list[QualityIssue] = []
    if invoice.doc_date > today:
        issues.append(QualityIssue(code="future_date", message=f"Date {invoice.doc_date} > today"))
    if today - invoice.doc_date > MAX_DOCUMENT_AGE:
        issues.append(QualityIssue(code="old_document", message="Document is older than 3 years"))
    if invoice.order_number is None:
        issues.append(
            QualityIssue(code="no_order", message="No purchase order", severity=Severity.INFO)
        )
    seller = (registry or {}).get(invoice.seller.edrpou or "", {})
    if seller and seller.get("status") != "зареєстровано":
        issues.append(
            QualityIssue(code="seller_not_active", message=f"Seller status: {seller['status']}")
        )
    confirmed_vat_payer = invoice.seller.vat_payer or seller.get("vat", {}).get("is_payer", False)
    if invoice.vat and not confirmed_vat_payer:
        issues.append(
            QualityIssue(code="vat_payer_not_confirmed", message="VAT charged by a non-payer")
        )
    if any(line.vat_rate is VatRate.EXEMPT for line in invoice.lines) and invoice.vat:
        issues.append(QualityIssue(code="mixed_vat", message="Exempt lines in a VAT invoice"))
    return issues
