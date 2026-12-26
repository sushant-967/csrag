import hashlib
from pathlib import Path
from uuid import UUID

from temporalio.client import Client

from app.config.settings import Settings
from app.parsing.pdf_parser import PdfParser
from app.parsing.section_chunker import SectionChunker
from app.repositories.document_repository import DocumentRepository
from app.repositories.vector_repository import VectorRepository
from app.schemas.document import Document, DocumentStatus
from app.services.ingestion_service import IngestionService

TASK_QUEUE = "ingestion-queue"


class DocumentIngestionService:
    """Service layer supporting both synchronous and asynchronous (Temporal) ingestion."""

    def __init__(
        self,
        *,
        pdf_parser: PdfParser,
        chunker: SectionChunker,
        vector_repo: VectorRepository,
        document_repo: DocumentRepository,
        temporal_url: str = "localhost:7233",
    ) -> None:
        self.pdf_parser = pdf_parser
        self.chunker = chunker
        self.vector_repo = vector_repo
        self.document_repo = document_repo
        self.temporal_url = temporal_url

    @classmethod
    def from_settings(
        cls,
        settings: Settings,
        document_repo: DocumentRepository,
        *,
        temporal_url: str = "localhost:7233",
    ) -> "DocumentIngestionService":
        return cls(
            pdf_parser=PdfParser.from_settings(settings),
            chunker=SectionChunker.from_settings(settings),
            vector_repo=VectorRepository.from_settings(settings),
            document_repo=document_repo,
            temporal_url=temporal_url,
        )

    def _create_record(self, pdf_path: Path) -> Document:
        self.pdf_parser.validate(pdf_path)
        data = pdf_path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        return self.document_repo.create(
            filename=pdf_path.name,
            storage_path=str(pdf_path),
            content_sha256=digest,
            byte_size=len(data),
        )

    async def ingest_sync(self, pdf_path: Path) -> tuple[Document, int]:
        """Validate, parse, chunk, and store vectors synchronously."""
        doc = self._create_record(pdf_path)
        await self.document_repo.update_status(doc.id, DocumentStatus.PROCESSING)

        try:
            parsed = await self.pdf_parser.parse(str(pdf_path))
            chunks = await self.chunker.chunk_sections(parsed.sections, parsed.source)
            await self.vector_repo.upsert(doc.id, chunks)
        except Exception as exc:
            await self.document_repo.update_status(
                doc.id,
                DocumentStatus.FAILED,
                error_message=str(exc),
            )
            raise

        updated = await self.document_repo.update_status(
            doc.id,
            DocumentStatus.READY,
            chunk_count=len(chunks),
        )
        return updated, len(chunks)

    async def ingest_async(self, pdf_path: Path) -> tuple[Document, str]:
        """Create the document record and enqueue ingestion on Temporal."""
        doc = self._create_record(pdf_path)
        await self.document_repo.update_status(doc.id, DocumentStatus.PROCESSING)

        client = await Client.connect(self.temporal_url)
        workflow_id = f"ingest-{doc.id}"
        await client.start_workflow(
            IngestionService.ingest,
            args=[str(pdf_path), doc.id],
            id=workflow_id,
            task_queue=TASK_QUEUE,
        )
        updated = self.document_repo.get(doc.id) or doc
        return updated, workflow_id

    def get_document(self, document_id: UUID) -> Document | None:
        return self.document_repo.get(document_id)
