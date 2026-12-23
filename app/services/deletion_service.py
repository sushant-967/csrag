from datetime import timedelta
from uuid import UUID

from temporalio import workflow

with workflow.unsafe.imports_passed_through():
    from app.repositories.document_repository import DocumentRepository
    from app.repositories.vector_repository import VectorRepository


@workflow.defn
class DocumentDeletionWorkflow:
    """Orchestrates ordered deletion: Qdrant vectors first, then Postgres record."""

    @workflow.run
    async def delete(self, document_id: UUID) -> bool:
        await workflow.execute_activity(
            VectorRepository.delete,
            document_id,
            start_to_close_timeout=timedelta(minutes=2),
        )
        return await workflow.execute_activity(
            DocumentRepository.delete,
            document_id,
            start_to_close_timeout=timedelta(seconds=30),
        )
