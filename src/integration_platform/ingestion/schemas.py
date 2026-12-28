from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel


class Source(StrEnum):
    ERP_1C = "erp_1c"
    EXCEL = "excel"
    VCHASNO = "vchasno"
    MEDOC = "medoc"
    YOUCONTROL = "youcontrol"


class SyncAccepted(BaseModel):
    job_id: UUID
    source: Source
    status: str = "queued"
    requested_by: str
