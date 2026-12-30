from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.exceptions import ValidationAppError
from app.core.llm_client import StructuredLLMResponse
from app.core.prompt_manager import PromptManager
from app.modules.email.schemas import (
    EmailAction,
    EmailGeneratedOutput,
    EmailRequest,
    EmailTone,
)
from app.modules.email.service import EmailService
from app.schemas.common import UsageInfo


@pytest.mark.asyncio
async def test_email_service_generates_structured_email(
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    parsed = EmailGeneratedOutput(
        subject="Follow-up on Q4 Roadmap Review",
        body="Hi Priya,\n\nThanks for meeting today. Please share your feedback by Friday.\n\nBest,\nArjun",
        tone="professional",
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=parsed,
        raw_text=parsed.model_dump_json(),
        model="gemini-2.5-flash",
        usage=UsageInfo(prompt_tokens=40, completion_tokens=30, total_tokens=70),
    )

    service = EmailService(mock_llm_client, prompt_manager, test_settings)
    request = EmailRequest(
        action=EmailAction.GENERATE,
        tone=EmailTone.PROFESSIONAL,
        prompt="Follow up on Q4 roadmap meeting and ask for feedback by Friday.",
        recipient="Priya",
        sender_name="Arjun",
    )

    result = await service.process_email(request)

    assert result.success is True
    assert result.subject == "Follow-up on Q4 Roadmap Review"
    assert "Priya" in result.body
    assert result.tone == "professional"
    assert result.action == EmailAction.GENERATE
    assert result.usage is not None
    assert result.usage.total_tokens == 70


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "action,expected_phrase",
    [
        (EmailAction.REWRITE, "Rewrite the existing email"),
        (EmailAction.IMPROVE_GRAMMAR, "Correct all grammar"),
        (EmailAction.SHORTEN, "Shorten the existing email"),
        (EmailAction.EXPAND, "Expand the existing email"),
        (EmailAction.CHANGE_TONE, "Convert the tone of the existing email"),
    ],
)
async def test_email_service_rewrite_actions_use_correct_prompt(
    action: EmailAction,
    expected_phrase: str,
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    parsed = EmailGeneratedOutput(
        subject="Updated Subject",
        body="Updated body text.",
        tone="casual",
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=parsed,
        raw_text=parsed.model_dump_json(),
        model="gemini-2.5-flash",
    )

    service = EmailService(mock_llm_client, prompt_manager, test_settings)
    request = EmailRequest(
        action=action,
        tone=EmailTone.CASUAL,
        existing_email="hey can u send report asap thx",
        include_subject=False,
    )

    result = await service.process_email(request)

    assert result.success is True
    assert result.subject == ""  # omitted when include_subject=False
    assert result.action == action
    prompt_sent = mock_llm_client.generate_structured_response.call_args.kwargs["contents"]
    assert expected_phrase in prompt_sent


@pytest.mark.asyncio
async def test_email_service_enforces_input_length_limit(
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    service = EmailService(mock_llm_client, prompt_manager, test_settings)
    request = EmailRequest(
        action=EmailAction.GENERATE,
        prompt="a" * (test_settings.email_max_input_length + 1),
    )
    with pytest.raises(ValidationAppError, match="exceeds maximum allowed length"):
        await service.process_email(request)


def test_email_endpoint_validation_and_success(
    app_client: TestClient,
    mock_llm_client: MagicMock,
) -> None:
    # Missing prompt for generate
    resp_invalid = app_client.post(
        "/api/v1/email/generate",
        json={"action": "generate", "tone": "formal"},
    )
    assert resp_invalid.status_code == 422

    # Missing existing_email for shorten
    resp_invalid_rewrite = app_client.post(
        "/api/v1/email/generate",
        json={"action": "shorten", "tone": "professional"},
    )
    assert resp_invalid_rewrite.status_code == 422

    # Valid call
    parsed = EmailGeneratedOutput(
        subject="Leave Request",
        body="Dear Manager, I would like to request leave on Monday.",
        tone="formal",
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=parsed,
        raw_text=parsed.model_dump_json(),
        model="gemini-2.5-flash",
    )
    resp_ok = app_client.post(
        "/api/v1/email/generate",
        json={
            "action": "generate",
            "tone": "formal",
            "prompt": "Request one day of leave on Monday.",
        },
    )
    assert resp_ok.status_code == 200
    data = resp_ok.json()
    assert data["success"] is True
    assert data["subject"] == "Leave Request"
    assert data["tone"] == "formal"
