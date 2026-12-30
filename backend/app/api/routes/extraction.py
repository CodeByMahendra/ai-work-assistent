from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.core.llm_client import GeminiClient, get_llm_client
from app.core.prompt_manager import PromptManager, get_prompt_manager
from app.modules.extraction.schemas import ExtractionParseRequest, ExtractionParseResponse
from app.modules.extraction.service import ExtractionService
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/extraction", tags=["Data Extractor"])


def get_extraction_service(
    llm_client: GeminiClient = Depends(get_llm_client),
    prompt_manager: PromptManager = Depends(get_prompt_manager),
    settings: Settings = Depends(get_settings),
) -> ExtractionService:
    return ExtractionService(llm_client=llm_client, prompt_manager=prompt_manager, settings=settings)


@router.post(
    "/parse",
    response_model=ExtractionParseResponse,
    summary="Extract structured entities from unstructured text",
    description="Extracts names, emails, phones, dates, amounts, organizations, tasks, and entities without inventing missing values.",
    responses={422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def parse_extraction_endpoint(
    request: ExtractionParseRequest,
    service: ExtractionService = Depends(get_extraction_service),
) -> ExtractionParseResponse:
    return await service.parse_text(request)
