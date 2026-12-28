from uuid import UUID

from pydantic import BaseModel

from integration_platform.contracts import SourceSystem

Source = SourceSystem  # step 2 name; the list of sources now lives in contracts


class SyncAccepted(BaseModel):
    job_id: UUID
    source: Source
    status: str = "queued"
    requested_by: str
