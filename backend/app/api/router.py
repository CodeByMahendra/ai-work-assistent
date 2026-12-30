from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import (
    chat,
    decision,
    document,
    email,
    extraction,
    interview,
    rag,
    tasks,
    translation,
    usage,
)

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(chat.router)
api_router.include_router(email.router)
api_router.include_router(translation.router)
api_router.include_router(document.router)
api_router.include_router(decision.router)
api_router.include_router(tasks.router)
api_router.include_router(interview.router)
api_router.include_router(extraction.router)
api_router.include_router(rag.router)
api_router.include_router(usage.router)
