"""Events that modules (and later services) send to each other. Used from step 8 on."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

from integration_platform.contracts.models import SourceSystem


class DocumentReceived(BaseModel):
    """A connector fetched a document and saved the original. Ingestion will validate it."""

    model_config = ConfigDict(frozen=True)

    event_type: Literal["document.received"] = "document.received"
    event_id: UUID = Field(default_factory=uuid4)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source_system: SourceSystem
    external_id: str
    document_type: Literal["invoice", "purchase_order", "stock_movement"]
