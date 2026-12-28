"""Response models of the documents API. Full canonical models come in step 3."""

from datetime import date
from decimal import Decimal
from enum import StrEnum

from pydantic import BaseModel


class DocumentStatus(StrEnum):
    RECEIVED = "received"
    VALIDATED = "validated"
    QUARANTINED = "quarantined"


class DocumentOut(BaseModel):
    id: int
    source: str
    number: str
    doc_date: date
    counterparty_edrpou: str
    total: Decimal
    status: DocumentStatus


class DocumentList(BaseModel):
    items: list[DocumentOut]
    total: int
    limit: int
    offset: int
