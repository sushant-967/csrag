from pydantic import BaseModel

from app.schemas.document import Document


class IngestRequest(BaseModel):
    pdf_path: str


class SyncIngestResponse(BaseModel):
    document: Document
    chunk_count: int


class AsyncIngestResponse(BaseModel):
    document: Document
    workflow_id: str
    status: str = "accepted"
