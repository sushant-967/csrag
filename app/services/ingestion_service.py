from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

from langchain_core.documents import Document
from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from app.config.settings import Settings
    from app.parsing.pdf_parser import PdfParser
    from app.parsing.section_chunker import SectionChunker
    from app.repositories.document_repository import DocumentRepository
    from app.repositories.vector_repository import VectorRepository
    from app.schemas.document import DocumentStatus


@workflow.defn
class IngestionService:
    """Orchestrates PDF parsing, section chunking, and vector storage."""

    @workflow.run
    async def ingest(self, pdf_path: str, *, document_id: UUID | None = None) -> list[Document]:
        """Parse a PDF, chunk its sections, and store the chunks in Qdrant."""
        doc_id = document_id or workflow.uuid4()

        parsed = await workflow.execute_activity(
            PdfParser.parse,
            pdf_path,
            start_to_close_timeout=timedelta(minutes=20),
        )
        chunks = await workflow.execute_activity(
            SectionChunker.chunk_sections,
            args=[parsed.sections, parsed.source],
            start_to_close_timeout=timedelta(minutes=2),
        )
        await workflow.execute_activity(
            VectorRepository.upsert,
            args=[doc_id, chunks],
            start_to_close_timeout=timedelta(minutes=5),
        )
        return chunks
