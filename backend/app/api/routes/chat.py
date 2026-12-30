from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.dependencies import AuthContext, get_auth_context
from app.config import Settings, get_settings
from app.core.llm_client import GeminiClient, get_llm_client
from app.core.prompt_manager import PromptManager, get_prompt_manager
from app.db.session import get_db
from app.modules.chat.schemas import ChatRequest, ChatResponse
from app.modules.chat.service import ChatService
from app.schemas.common import ErrorResponse

router = APIRouter(tags=["Chat"])


def get_chat_service(
    llm_client: GeminiClient = Depends(get_llm_client),
    prompt_manager: PromptManager = Depends(get_prompt_manager),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
    auth: AuthContext = Depends(get_auth_context),
) -> ChatService:
    return ChatService(
        llm_client=llm_client,
        prompt_manager=prompt_manager,
        settings=settings,
        db=db,
        owner_id=auth.user_id,
    )


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Smart AI Chat",
    description=(
        "Generate a contextual response using Gemini. Supports multi-turn history, optional "
        "conversation summarization, optional DB persistence via conversation_id, "
        "allowlisted model selection, and generation parameter overrides."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Validation error"},
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
        502: {"model": ErrorResponse, "description": "Upstream Gemini error"},
        503: {"model": ErrorResponse, "description": "Gemini API key not configured"},
        504: {"model": ErrorResponse, "description": "Gemini request timeout"},
    },
)
async def chat_endpoint(
    request: ChatRequest,
    service: ChatService = Depends(get_chat_service),
) -> ChatResponse:
    return await service.generate_chat_reply(request)


@router.post(
    "/chat/stream",
    summary="Smart AI Chat (Server-Sent Events Streaming)",
    description="Stream Gemini output incrementally as Server-Sent Events (meta, delta, done, error).",
    responses={
        200: {"content": {"text/event-stream": {}}, "description": "SSE stream"},
        422: {"model": ErrorResponse, "description": "Validation error"},
    },
)
async def chat_stream_endpoint(
    request: ChatRequest,
    http_request: Request,
    service: ChatService = Depends(get_chat_service),
) -> StreamingResponse:
    async def event_generator():
        async for sse_chunk in service.stream_chat_reply(request):
            if await http_request.is_disconnected():
                break
            yield sse_chunk

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
