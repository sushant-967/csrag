from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, status

from app.repositories.document_repository import DuplicateDocumentError
from app.schemas.document import Document
from app.schemas.ingestion import AsyncIngestResponse, IngestRequest, SyncIngestResponse
from app.services.document_service import DocumentIngestionService

router = APIRouter(prefix="/documents", tags=["documents"])


def _get_service(request: Request) -> DocumentIngestionService:
    return request.app.state.ingestion_service


@router.post("/ingest/sync", response_model=SyncIngestResponse)
async def ingest_document_sync(body: IngestRequest, request: Request) -> SyncIngestResponse:
    service = _get_service(request)
    try:
        doc, chunk_count = await service.ingest_sync(Path(body.pdf_path))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DuplicateDocumentError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return SyncIngestResponse(document=doc, chunk_count=chunk_count)


@router.post(
    "/ingest/async",
    response_model=AsyncIngestResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def ingest_document_async(body: IngestRequest, request: Request) -> AsyncIngestResponse:
    service = _get_service(request)
    try:
        doc, workflow_id = await service.ingest_async(Path(body.pdf_path))
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DuplicateDocumentError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return AsyncIngestResponse(document=doc, workflow_id=workflow_id)


@router.get("/{document_id}", response_model=Document)
def get_document(document_id: UUID, request: Request) -> Document:
    service = _get_service(request)
    doc = service.get_document(document_id)
    if doc is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="document not found")
    return doc
