from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config.settings import get_settings
from app.database.mongodb import MongoRepository
from app.database.postgres import PostgresRepository
from app.database.seed import ensure_databases_ready
from app.services.orchestrator import VoiceAgentOrchestrator

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    pg_repo = PostgresRepository(settings=settings)
    mongo_repo = MongoRepository(settings=settings)

    try:
        await ensure_databases_ready(pg_repo, mongo_repo)
        logger.info("PostgreSQL and MongoDB initialized and ready.")
    except Exception as exc:
        logger.error("Database startup initialization warning: %s", exc)

    orchestrator = VoiceAgentOrchestrator(pg_repo=pg_repo, mongo_repo=mongo_repo, settings=settings)

    app.state.settings = settings
    app.state.pg_repo = pg_repo
    app.state.mongo_repo = mongo_repo
    app.state.orchestrator = orchestrator

    try:
        yield
    finally:
        pg_repo.close()
        mongo_repo.close()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="LangGraph-orchestrated Voice AI confirmation, detail extraction, RAG, and technician scheduling platform.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


app = create_app()
