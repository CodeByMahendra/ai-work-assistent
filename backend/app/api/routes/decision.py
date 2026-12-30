from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.core.llm_client import GeminiClient, get_llm_client
from app.core.prompt_manager import PromptManager, get_prompt_manager
from app.modules.decision.schemas import DecisionAnalyzeRequest, DecisionAnalyzeResponse
from app.modules.decision.service import DecisionService
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/decision", tags=["Decision Assistant"])


def get_decision_service(
    llm_client: GeminiClient = Depends(get_llm_client),
    prompt_manager: PromptManager = Depends(get_prompt_manager),
    settings: Settings = Depends(get_settings),
) -> DecisionService:
    return DecisionService(llm_client=llm_client, prompt_manager=prompt_manager, settings=settings)


@router.post(
    "/analyze",
    response_model=DecisionAnalyzeResponse,
    summary="Compare options and analyze trade-offs",
    description="Returns structured summary, options, pros, cons, risks, recommendation, and considerations.",
    responses={422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def analyze_decision_endpoint(
    request: DecisionAnalyzeRequest,
    service: DecisionService = Depends(get_decision_service),
) -> DecisionAnalyzeResponse:
    return await service.analyze_decision(request)
