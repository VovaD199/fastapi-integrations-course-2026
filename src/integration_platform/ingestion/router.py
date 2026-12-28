from uuid import uuid4

from fastapi import APIRouter, status

from integration_platform.core import CurrentUser, ErrorResponse
from integration_platform.ingestion.schemas import Source, SyncAccepted

router = APIRouter(prefix="/sync", tags=["sync"], responses={401: {"model": ErrorResponse}})


@router.post("/{source}", status_code=status.HTTP_202_ACCEPTED, response_model=SyncAccepted)
async def start_sync(source: Source, user: CurrentUser) -> SyncAccepted:
    """Stub: accept a sync request. Real background jobs (ARQ) come in step 8."""
    return SyncAccepted(job_id=uuid4(), source=source, requested_by=user.username)
