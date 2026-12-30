from __future__ import annotations

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.core.llm_client import GeminiClient, get_llm_client
from app.core.prompt_manager import PromptManager, get_prompt_manager
from app.modules.email.schemas import EmailRequest, EmailResponse
from app.modules.email.service import EmailService
from app.schemas.common import ErrorResponse

router = APIRouter(prefix="/email", tags=["Email Assistant"])


def get_email_service(
    llm_client: GeminiClient = Depends(get_llm_client),
    prompt_manager: PromptManager = Depends(get_prompt_manager),
    settings: Settings = Depends(get_settings),
) -> EmailService:
    return EmailService(
        llm_client=llm_client,
        prompt_manager=prompt_manager,
        settings=settings,
    )


@router.post(
    "/generate",
    response_model=EmailResponse,
    summary="Generate or refine an email",
    description=(
        "Generate a new email or rewrite, fix grammar, shorten, expand, or change the tone "
        "of an existing email. Returns structured subject, body, and tone output."
    ),
    responses={
        422: {"model": ErrorResponse, "description": "Validation error"},
        429: {"model": ErrorResponse, "description": "Gemini API rate limit exceeded"},
        502: {"model": ErrorResponse, "description": "Upstream Gemini error"},
        503: {"model": ErrorResponse, "description": "Gemini API key not configured"},
        504: {"model": ErrorResponse, "description": "Gemini request timeout"},
    },
)
async def generate_email_endpoint(
    request: EmailRequest,
    service: EmailService = Depends(get_email_service),
) -> EmailResponse:
    return await service.process_email(request)
