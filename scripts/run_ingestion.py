import asyncio
import sys
from pathlib import Path
from uuid import uuid4

from temporalio.client import Client

from app.services.ingestion_service import IngestionService
from app.worker import TASK_QUEUE


async def main() -> None:
    if len(sys.argv) < 2:
        print("Usage: python -m scripts.run_ingestion <path-to-pdf>")
        sys.exit(1)

    pdf_path = str(Path(sys.argv[1]))
    client = await Client.connect("localhost:7233")

    chunks = await client.execute_workflow(
        IngestionService.ingest,
        pdf_path,
        id=f"ingest-{uuid4()}",
        task_queue=TASK_QUEUE,
    )
    print(f"Ingestion complete: {len(chunks)} chunks stored.")


if __name__ == "__main__":
    asyncio.run(main())
