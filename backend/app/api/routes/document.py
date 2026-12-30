from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.core.llm_client import GeminiClient, get_llm_client
from app.core.prompt_manager import PromptManager, get_prompt_manager
from app.modules.document.schemas import DocumentAnalyzeRequest, DocumentAnalyzeResponse
from app.modules.document.service import DocumentService
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/document", tags=["Document Analyzer"])


def get_document_service(
    llm_client: GeminiClient = Depends(get_llm_client),
    prompt_manager: PromptManager = Depends(get_prompt_manager),
    settings: Settings = Depends(get_settings),
) -> DocumentService:
    return DocumentService(llm_client=llm_client, prompt_manager=prompt_manager, settings=settings)


@router.post(
    "/analyze",
    response_model=DocumentAnalyzeResponse,
    summary="Analyze user-provided text (direct context, not RAG)",
    description=(
        "Summarize, explain, extract key points/action items/information, or answer questions "
        "strictly from the supplied text. Rejects oversized inputs instead of silently truncating."
    ),
    responses={422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def analyze_document_endpoint(
    request: DocumentAnalyzeRequest,
    service: DocumentService = Depends(get_document_service),
) -> DocumentAnalyzeResponse:
    return await service.analyze_document(request)
