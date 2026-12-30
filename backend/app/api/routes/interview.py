from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.core.llm_client import GeminiClient, get_llm_client
from app.core.prompt_manager import PromptManager, get_prompt_manager
from app.modules.interview.schemas import (
    InterviewEvaluateRequest,
    InterviewEvaluateResponse,
    InterviewGenerateRequest,
    InterviewGenerateResponse,
)
from app.modules.interview.service import InterviewService
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/interview", tags=["Interview Coach"])


def get_interview_service(
    llm_client: GeminiClient = Depends(get_llm_client),
    prompt_manager: PromptManager = Depends(get_prompt_manager),
    settings: Settings = Depends(get_settings),
) -> InterviewService:
    return InterviewService(llm_client=llm_client, prompt_manager=prompt_manager, settings=settings)


@router.post(
    "/generate",
    response_model=InterviewGenerateResponse,
    summary="Generate technical interview questions",
    responses={422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def generate_interview_questions_endpoint(
    request: InterviewGenerateRequest,
    service: InterviewService = Depends(get_interview_service),
) -> InterviewGenerateResponse:
    return await service.generate_questions(request)


@router.post(
    "/evaluate",
    response_model=InterviewEvaluateResponse,
    summary="Evaluate a candidate answer using a transparent 100-point rubric",
    responses={422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
)
async def evaluate_interview_answer_endpoint(
    request: InterviewEvaluateRequest,
    service: InterviewService = Depends(get_interview_service),
) -> InterviewEvaluateResponse:
    return await service.evaluate_answer(request)
