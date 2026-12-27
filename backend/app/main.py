from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.api.security import IdempotencyCache, InMemoryRateLimiter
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
    app.state.rate_limiter = InMemoryRateLimiter()
    app.state.idempotency_cache = IdempotencyCache()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization", "X-API-Key", "Idempotency-Key"],
    )

    @app.middleware("http")
    async def security_and_rate_limit_middleware(request: Request, call_next):
        # 1. Payload size guard (Content-Length check + body read limit)
        content_len = request.headers.get("content-length")
        if content_len and content_len.isdigit() and int(content_len) > settings.max_request_body_bytes:
            return JSONResponse(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                content={"detail": "Request payload exceeds maximum allowed size (1 MB)."},
            )
        if request.method in {"POST", "PUT", "PATCH"}:
            body = await request.body()
            if len(body) > settings.max_request_body_bytes:
                return JSONResponse(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    content={"detail": "Request payload exceeds maximum allowed size (1 MB)."},
                )

        # 2. Sliding-window rate limit on /api/ endpoints
        if request.url.path.startswith("/api/") and request.url.path != "/api/health":
            client_ip = request.client.host if request.client else "unknown"
            allowed, retry_after = app.state.rate_limiter.check(
                key=f"{client_ip}:{request.method}",
                limit=settings.rate_limit_per_minute,
            )
            if not allowed:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={"detail": "Rate limit exceeded. Please retry shortly."},
                    headers={"Retry-After": str(retry_after)},
                )

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), geolocation=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error processing %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal server error. Please check server logs."},
        )

    app.include_router(router)

    @app.get("/health", tags=["Health"])
    async def root_health() -> dict[str, str]:
        return {"status": "ok", "service": settings.app_name}

    return app


app = create_app()
