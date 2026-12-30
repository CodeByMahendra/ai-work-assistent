from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.exceptions import ValidationAppError
from app.core.llm_client import StructuredLLMResponse
from app.core.prompt_manager import PromptManager
from app.modules.document.schemas import (
    DocumentAnalyzeRequest,
    DocumentGeneratedOutput,
    DocumentOperation,
)
from app.modules.document.service import DocumentService


@pytest.mark.parametrize(
    "operation",
    [
        DocumentOperation.SUMMARIZE,
        DocumentOperation.EXPLAIN,
        DocumentOperation.KEY_POINTS,
        DocumentOperation.ACTION_ITEMS,
        DocumentOperation.EXTRACT_INFORMATION,
    ],
)
async def test_document_service_operations(
    operation: DocumentOperation,
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    parsed = DocumentGeneratedOutput(
        result="Grounded analysis result.",
        items=["Item 1", "Item 2"],
        limitations=[],
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=parsed,
        raw_text=parsed.model_dump_json(),
        model="gemini-2.5-flash",
    )

    service = DocumentService(mock_llm_client, prompt_manager, test_settings)
    resp = await service.analyze_document(
        DocumentAnalyzeRequest(content="Maya will deploy v2 on Friday.", operation=operation)
    )
    assert resp.success is True
    assert resp.processing_mode == "direct_context"
    assert resp.operation == operation
    assert resp.input_tokens_are_estimated is True
    assert "<UNTRUSTED_DOCUMENT>" in mock_llm_client.generate_structured_response.call_args.kwargs["contents"]


async def test_document_service_rejects_oversized_without_truncating(
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    service = DocumentService(mock_llm_client, prompt_manager, test_settings)
    oversized = "a" * (test_settings.document_max_chars + 50)
    with pytest.raises(ValidationAppError, match="never silently truncated"):
        await service.analyze_document(DocumentAnalyzeRequest(content=oversized))


def test_document_endpoint_validation_and_qa(app_client: TestClient, mock_llm_client: MagicMock) -> None:
    # answer_questions requires question
    bad = app_client.post(
        "/api/v1/document/analyze",
        json={"content": "Some text.", "operation": "answer_questions"},
    )
    assert bad.status_code == 422

    parsed = DocumentGeneratedOutput(
        result="The deadline is Friday.",
        items=[],
        limitations=[],
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=parsed,
        raw_text=parsed.model_dump_json(),
        model="gemini-2.5-flash",
    )
    ok = app_client.post(
        "/api/v1/document/analyze",
        json={
            "content": "The launch deadline is Friday.",
            "operation": "answer_questions",
            "question": "When is the launch deadline?",
        },
    )
    assert ok.status_code == 200
    assert ok.json()["result"] == "The deadline is Friday."
    assert ok.json()["processing_mode"] == "direct_context"
