"""In-memory stub storage. Replaced by PostgreSQL in step 6."""

from datetime import date
from decimal import Decimal

from integration_platform.contracts import SourceSystem
from integration_platform.documents.schemas import DocumentOut, DocumentStatus

_DOCUMENTS = [
    DocumentOut(
        id=1,
        source=SourceSystem.VCHASNO,
        number="РН-000125",
        doc_date=date(2026, 11, 24),
        counterparty_tax_id="00123458",
        total=Decimal("1200.00"),
        status=DocumentStatus.VALIDATED,
    ),
    DocumentOut(
        id=2,
        source=SourceSystem.MEDOC,
        number="ПН-77",
        doc_date=date(2026, 12, 1),
        counterparty_tax_id="31234562",
        total=Decimal("18540.00"),
        status=DocumentStatus.RECEIVED,
    ),
    DocumentOut(
        id=3,
        source=SourceSystem.ERP_1C,
        number="ЗП-0042",
        doc_date=date(2026, 11, 20),
        counterparty_tax_id="00123458",
        total=Decimal("1000.00"),
        status=DocumentStatus.QUARANTINED,
    ),
]


class InMemoryDocumentRepository:
    def __init__(self, documents: list[DocumentOut] | None = None) -> None:
        self._documents = list(_DOCUMENTS if documents is None else documents)

    async def list(
        self, status: DocumentStatus | None, limit: int, offset: int
    ) -> tuple[list[DocumentOut], int]:
        rows = [d for d in self._documents if status is None or d.status == status]
        return rows[offset : offset + limit], len(rows)

    async def get(self, document_id: int) -> DocumentOut | None:
        return next((d for d in self._documents if d.id == document_id), None)


_repository = InMemoryDocumentRepository()


def get_repository() -> InMemoryDocumentRepository:
    return _repository
