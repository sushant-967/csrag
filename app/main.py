import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routers.documents import router as documents_router
from app.api.routers.health import router as health_router
from app.config.settings import Settings
from app.db.migrate import upgrade_database
from app.db.session import open_database
from app.repositories.document_repository import DocumentRepository
from app.services.document_service import DocumentIngestionService


@asynccontextmanager
async def _lifespan(application: FastAPI) -> AsyncIterator[None]:
    config: Settings = application.state.settings
    if application.state.migrate:
        await asyncio.to_thread(upgrade_database, config.database_url)
    db = open_database(config.database_url)
    doc_repo = DocumentRepository(db.sessions)
    application.state.db = db
    application.state.ingestion_service = DocumentIngestionService.from_settings(config, doc_repo)
    try:
        yield
    finally:
        db.close()


def create_app(settings: Settings | None = None, *, migrate: bool = True) -> FastAPI:
    config = settings if settings is not None else Settings()
    application = FastAPI(title=config.app_name, lifespan=_lifespan)
    application.state.settings = config
    application.state.migrate = migrate
    application.include_router(health_router)
    application.include_router(documents_router)
    return application


app = create_app()
