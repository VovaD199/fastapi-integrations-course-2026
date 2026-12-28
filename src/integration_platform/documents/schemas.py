"""Response models of the documents API. Field types come from the shared contracts."""

from datetime import date
from enum import StrEnum

from pydantic import BaseModel

from integration_platform.contracts import Edrpou, Money


class DocumentStatus(StrEnum):
    RECEIVED = "received"
    VALIDATED = "validated"
    QUARANTINED = "quarantined"


class DocumentOut(BaseModel):
    id: int
    source: str
    number: str
    doc_date: date
    counterparty_edrpou: Edrpou
    total: Money
    status: DocumentStatus


class DocumentList(BaseModel):
    items: list[DocumentOut]
    total: int
    limit: int
    offset: int
