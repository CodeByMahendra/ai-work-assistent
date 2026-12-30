from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.exceptions import ValidationAppError
from app.core.llm_client import StructuredLLMResponse
from app.core.prompt_manager import PromptManager
from app.modules.decision.schemas import DecisionAnalyzeRequest, DecisionGeneratedOutput
from app.modules.decision.service import DecisionService


async def test_decision_service_returns_structured_comparison(
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    parsed = DecisionGeneratedOutput(
        summary="PostgreSQL offers better concurrency; SQLite is simpler for local dev.",
        options=["PostgreSQL", "SQLite"],
        pros={"PostgreSQL": ["Concurrent writes"], "SQLite": ["Zero setup"]},
        cons={"PostgreSQL": ["Ops overhead"], "SQLite": ["Single-writer bottleneck"]},
        risks=["SQLite may require migration under growth."],
        recommendation="Consider PostgreSQL for production workloads assuming multi-user traffic.",
        considerations=["Expected write concurrency", "Hosting budget"],
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=parsed,
        raw_text=parsed.model_dump_json(),
        model="gemini-2.5-flash",
    )

    service = DecisionService(mock_llm_client, prompt_manager, test_settings)
    result = await service.analyze_decision(
        DecisionAnalyzeRequest(
            question="Which database should we pick?",
            options=["PostgreSQL", "SQLite"],
            criteria=["concurrency", "ops cost"],
        )
    )
    assert result.success is True
    assert result.options == ["PostgreSQL", "SQLite"]
    assert "not a guaranteed outcome" in result.uncertainty_note


async def test_decision_service_enforces_max_options(
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    service = DecisionService(mock_llm_client, prompt_manager, test_settings)
    req = DecisionAnalyzeRequest(
        question="Pick one",
        options=["A", "B", "C", "D", "E"],
    )
    with pytest.raises(ValidationAppError, match="Too many options"):
        await service.analyze_decision(req)


def test_decision_endpoint_requires_two_options(app_client: TestClient) -> None:
    resp = app_client.post(
        "/api/v1/decision/analyze",
        json={"question": "Pick one", "options": ["Only one"]},
    )
    assert resp.status_code == 422
