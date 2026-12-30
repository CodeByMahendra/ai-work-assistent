from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.core.llm_client import GeminiClient, get_llm_client
from app.core.prompt_manager import PromptManager, get_prompt_manager
from app.modules.translation.schemas import TranslationRequest, TranslationResponse
from app.modules.translation.service import TranslationService
from app.schemas.common import ErrorResponse

router = APIRouter(tags=["Language Assistant"])


def get_translation_service(
    llm_client: GeminiClient = Depends(get_llm_client),
    prompt_manager: PromptManager = Depends(get_prompt_manager),
    settings: Settings = Depends(get_settings),
) -> TranslationService:
    return TranslationService(
        llm_client=llm_client,
        prompt_manager=prompt_manager,
        settings=settings,
    )


@router.post(
    "/translation",
    response_model=TranslationResponse,
    summary="Translate or enhance text",
    description=(
        "Supports English-to-Hindi, Hindi-to-English, and Hinglish translation, "
        "grammar correction, sentence improvement, and tone conversion."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Validation error"},
        429: {"model": ErrorResponse, "description": "Gemini API rate limit exceeded"},
        502: {"model": ErrorResponse, "description": "Upstream Gemini error"},
        503: {"model": ErrorResponse, "description": "Gemini API key not configured"},
        504: {"model": ErrorResponse, "description": "Gemini request timeout"},
    },
)
async def translation_endpoint(
    request: TranslationRequest,
    service: TranslationService = Depends(get_translation_service),
) -> TranslationResponse:
    return await service.process_translation(request)
