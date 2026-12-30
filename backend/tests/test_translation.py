from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.exceptions import ValidationAppError
from app.core.llm_client import StructuredLLMResponse
from app.core.prompt_manager import PromptManager
from app.modules.translation.schemas import (
    LanguageOperation,
    LanguageTone,
    TranslationGeneratedOutput,
    TranslationRequest,
)
from app.modules.translation.service import TranslationService
from app.schemas.common import UsageInfo


@pytest.mark.asyncio
async def test_translation_service_english_to_hindi(
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    parsed = TranslationGeneratedOutput(
        result="कृपया आज शाम तक रिपोर्ट भेज दें।",
        detected_language="English",
        notes=None,
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=parsed,
        raw_text=parsed.model_dump_json(),
        model="gemini-2.5-flash",
        usage=UsageInfo(prompt_tokens=25, completion_tokens=15, total_tokens=40),
    )

    service = TranslationService(mock_llm_client, prompt_manager, test_settings)
    request = TranslationRequest(
        text="Please send the report by this evening.",
        source_language="English",
        target_language="Hindi",
        operation=LanguageOperation.TRANSLATE,
    )

    result = await service.process_translation(request)

    assert result.success is True
    assert result.result == "कृपया आज शाम तक रिपोर्ट भेज दें।"
    assert result.source_language == "English"
    assert result.target_language == "Hindi"
    assert result.operation == LanguageOperation.TRANSLATE


@pytest.mark.asyncio
async def test_translation_service_hinglish_includes_roman_script_guidance(
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    parsed = TranslationGeneratedOutput(
        result="Please aaj shaam tak report bhej dena.",
        detected_language="English",
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=parsed,
        raw_text=parsed.model_dump_json(),
        model="gemini-2.5-flash",
    )

    service = TranslationService(mock_llm_client, prompt_manager, test_settings)
    request = TranslationRequest(
        text="Please send the report by this evening.",
        source_language="English",
        target_language="Hinglish",
        operation=LanguageOperation.TRANSLATE,
    )

    result = await service.process_translation(request)

    assert result.success is True
    prompt_sent = mock_llm_client.generate_structured_response.call_args.kwargs["contents"]
    assert "Latin (Roman) alphabet" in prompt_sent


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "operation,tone",
    [
        (LanguageOperation.GRAMMAR_CORRECTION, None),
        (LanguageOperation.SENTENCE_IMPROVEMENT, LanguageTone.POLITE),
        (LanguageOperation.TONE_CONVERSION, LanguageTone.PROFESSIONAL),
    ],
)
async def test_translation_service_non_translation_operations(
    operation: LanguageOperation,
    tone: LanguageTone | None,
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    parsed = TranslationGeneratedOutput(
        result="Improved output text.",
        detected_language="English",
        notes="Adjusted phrasing.",
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=parsed,
        raw_text=parsed.model_dump_json(),
        model="gemini-2.5-flash",
    )

    service = TranslationService(mock_llm_client, prompt_manager, test_settings)
    request = TranslationRequest(
        text="She go to office yesterday.",
        operation=operation,
        tone=tone,
    )

    result = await service.process_translation(request)

    assert result.success is True
    assert result.operation == operation
    assert result.target_language is None
    assert result.result == "Improved output text."


@pytest.mark.asyncio
async def test_translation_service_enforces_length_limit(
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    service = TranslationService(mock_llm_client, prompt_manager, test_settings)
    request = TranslationRequest(
        text="x" * (test_settings.translation_max_input_length + 1),
        operation=LanguageOperation.GRAMMAR_CORRECTION,
    )
    with pytest.raises(ValidationAppError, match="exceeds maximum allowed length"):
        await service.process_translation(request)


def test_translation_endpoint_validation_and_success(
    app_client: TestClient,
    mock_llm_client: MagicMock,
) -> None:
    # tone_conversion without tone fails
    resp_missing_tone = app_client.post(
        "/api/v1/translation",
        json={"text": "Send this now.", "operation": "tone_conversion"},
    )
    assert resp_missing_tone.status_code == 422

    # Hindi to English success
    parsed = TranslationGeneratedOutput(
        result="Please share the update before 5 PM.",
        detected_language="Hindi",
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=parsed,
        raw_text=parsed.model_dump_json(),
        model="gemini-2.5-flash",
    )
    resp_ok = app_client.post(
        "/api/v1/translation",
        json={
            "text": "कृपया शाम 5 बजे से पहले अपडेट साझा करें।",
            "source_language": "Hindi",
            "target_language": "English",
            "operation": "translate",
        },
    )
    assert resp_ok.status_code == 200
    data = resp_ok.json()
    assert data["success"] is True
    assert data["result"] == "Please share the update before 5 PM."
    assert data["detected_language"] == "Hindi"
