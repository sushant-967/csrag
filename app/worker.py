import asyncio

from temporalio.client import Client
from temporalio.worker import Worker

from app.config.settings import Settings
from app.db.session import open_database
from app.parsing.pdf_parser import PdfParser
from app.parsing.section_chunker import SectionChunker
from app.repositories.document_repository import DocumentRepository
from app.repositories.vector_repository import VectorRepository
from app.services.deletion_service import DocumentDeletionWorkflow
from app.services.ingestion_service import IngestionService

TASK_QUEUE = "ingestion-queue"


async def main() -> None:
    settings = Settings()
    client = await Client.connect("localhost:7233")

    db = open_database(settings.database_url)
    try:
        pdf_parser = PdfParser.from_settings(settings)
        chunker = SectionChunker.from_settings(settings)
        vector_repo = VectorRepository.from_settings(settings)
        document_repo = DocumentRepository(db.sessions)

        worker = Worker(
            client,
            task_queue=TASK_QUEUE,
            workflows=[IngestionService, DocumentDeletionWorkflow],
            activities=[
                pdf_parser.parse,
                chunker.chunk_sections,
                vector_repo.upsert,
                vector_repo.delete,
                document_repo.update_status,
                document_repo.delete,
            ],
        )
        await worker.run()
    finally:
        db.close()


if __name__ == "__main__":
    asyncio.run(main())
