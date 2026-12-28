"""Response models of the documents API. Field types come from the shared contracts."""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel

from integration_platform.contracts import Money, SourceSystem, TaxId


class DocumentStatus(StrEnum):
    RECEIVED = "received"
    VALIDATED = "validated"
    QUARANTINED = "quarantined"


class DocumentOut(BaseModel):
    id: int
    source: SourceSystem
    number: str
    doc_date: date
    counterparty_tax_id: TaxId  # ЄДРПОУ, or РНОКПП of a ФОП
    total: Money
    status: DocumentStatus


class DocumentList(BaseModel):
    items: list[DocumentOut]
    total: int
    limit: int
    offset: int
