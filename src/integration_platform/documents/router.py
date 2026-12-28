from typing import Annotated

from fastapi import APIRouter, Depends, Query

from integration_platform.core import CurrentUser, ErrorResponse, NotFoundError
from integration_platform.documents.repository import InMemoryDocumentRepository, get_repository
from integration_platform.documents.schemas import DocumentList, DocumentOut, DocumentStatus

router = APIRouter(
    prefix="/documents",
    tags=["documents"],
    responses={401: {"model": ErrorResponse}},
)

Repository = Annotated[InMemoryDocumentRepository, Depends(get_repository)]


@router.get("", response_model=DocumentList)
async def list_documents(
    user: CurrentUser,
    repo: Repository,
    status: DocumentStatus | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentList:
    items, total = await repo.list(status, limit, offset)
    return DocumentList(items=items, total=total, limit=limit, offset=offset)


@router.get("/{document_id}", response_model=DocumentOut, responses={404: {"model": ErrorResponse}})
async def get_document(document_id: int, user: CurrentUser, repo: Repository) -> DocumentOut:
    document = await repo.get(document_id)
    if document is None:
        raise NotFoundError(f"Document {document_id} not found")
    return document
