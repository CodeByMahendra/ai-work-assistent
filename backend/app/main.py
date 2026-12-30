from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.api.routes import health
from app.config import get_settings
from app.core.exceptions import register_exception_handlers
from app.core.guardrails import get_rate_limiter
from app.core.llm_client import init_llm_client, shutdown_llm_client
from app.core.logging_config import get_logger, setup_logging
from app.db.session import create_tables, dispose_db_engine, init_db_engine
from app.modules.rag.vector_store import close_vector_store
from app.utils.response_formatter import format_error_response


def _active_settings(app: FastAPI):
    override = app.dependency_overrides.get(get_settings)
    return override() if override is not None else get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = _active_settings(app)
    setup_logging(
        log_level=settings.log_level,
        gemini_api_key=settings.gemini_api_key.get_secret_value(),
    )
    logger = get_logger("app.main")

    get_rate_limiter(settings.rate_limit_requests_per_minute).configure(
        max_requests=settings.rate_limit_requests_per_minute
    )

    engine = init_db_engine(settings)
    if settings.database_url.startswith("sqlite"):
        create_tables(engine)
        logger.info("Using SQLite local database (set DATABASE_URL to PostgreSQL in production).")

    init_llm_client(settings)
    if settings.has_gemini_api_key:
        logger.info(
            "Starting %s v%s (env=%s, model=%s)",
            settings.app_name,
            settings.app_version,
            settings.app_env,
            settings.gemini_model,
        )
    else:
        logger.warning(
            "Starting %s v%s (env=%s) WITHOUT GEMINI_API_KEY configured. "
            "Health checks and direct Task CRUD will succeed; AI endpoints will return 503 until configured.",
            settings.app_name,
            settings.app_version,
            settings.app_env,
        )

    try:
        yield
    finally:
        await shutdown_llm_client()
        close_vector_store()
        dispose_db_engine()
        logger.info("Shutdown complete for %s", settings.app_name)


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Modular FastAPI backend for **AI Work Assistant** powered directly by the "
            "official Google Gen AI SDK (Gemini). Includes Chat (with SSE streaming & summarization), "
            "Email, Translation, Document Analyzer (direct context, not RAG), Decision Assistant, "
            "Smart Task Planner (SQLAlchemy + Gemini function calling), Interview Coach, "
            "Data Extractor, Guardrails, Token/Cost Tracking, and Evaluation."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    cors_origins = settings.get_cors_origins()
    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    req_logger = get_logger("app.requests")
    rate_limiter = get_rate_limiter(settings.rate_limit_requests_per_minute)

    @app.middleware("http")
    async def guardrails_and_logging_middleware(request: Request, call_next):
        active_settings = _active_settings(app)
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]

        # 1. Request body size guardrail (larger limit for multipart RAG document uploads)
        content_length = request.headers.get("content-length")
        if content_length and content_length.isdigit():
            is_rag_upload = (
                request.method == "POST"
                and request.url.path.rstrip("/") == "/api/v1/rag/documents"
            )
            max_allowed_bytes = (
                (active_settings.rag_max_file_size_mb * 1024 * 1024 + 65536)
                if is_rag_upload
                else active_settings.max_request_body_bytes
            )
            if int(content_length) > max_allowed_bytes:
                response = format_error_response(
                    code="PAYLOAD_TOO_LARGE",
                    message=(
                        f"Request body exceeds maximum allowed size of "
                        f"{max_allowed_bytes} bytes."
                    ),
                    status_code=413,
                )
                response.headers["X-Request-ID"] = request_id
                return response

        # 2. Sliding-window rate limiter on /api/ endpoints
        if active_settings.rate_limit_enabled and request.url.path.startswith("/api/"):
            client_host = request.client.host if request.client else "unknown"
            client_key = f"{client_host}:{request.headers.get('X-User-ID', 'default')}"
            allowed, retry_after = rate_limiter.check(client_key)
            if not allowed:
                response = format_error_response(
                    code="RATE_LIMIT_EXCEEDED",
                    message="Rate limit exceeded. Please try again shortly.",
                    status_code=429,
                    details={"retry_after_seconds": retry_after},
                )
                response.headers["Retry-After"] = str(retry_after)
                response.headers["X-Request-ID"] = request_id
                return response

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        req_logger.info(
            "%s %s -> %d (%.1fms) [req_id=%s]",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
        )
        return response

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(api_router)

    return app


app = create_app()
