from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.core.llm_client import StructuredLLMResponse
from app.modules.extraction.schemas import ExtractedEntities


def test_extraction_parse_success(app_client: TestClient, mock_llm_client: MagicMock) -> None:
    parsed = ExtractedEntities(
        names=["Ananya Rao"],
        emails=["ananya@novatech.example"],
        phone_numbers=["+91-9876543210"],
        dates=["2026-12-10"],
        amounts=["$4,500"],
        organizations=["NovaTech Pvt Ltd"],
        tasks=["Complete legal review"],
        important_entities=["Invoice #104"],
        uncertainties=[],
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=parsed,
        raw_text=parsed.model_dump_json(),
        model="gemini-2.5-flash",
    )

    resp = app_client.post(
        "/api/v1/extraction/parse",
        json={
            "text": "Invoice #104 from NovaTech Pvt Ltd for $4,500 on 2026-12-10. Ananya Rao (ananya@novatech.example, +91-9876543210). Task: Complete legal review."
        },
    )
    assert resp.status_code == 200
    data = resp.json()["data"]
    assert data["organizations"] == ["NovaTech Pvt Ltd"]
    assert data["amounts"] == ["$4,500"]
    assert data["emails"] == ["ananya@novatech.example"]


def test_extraction_rejects_blank_or_oversized(app_client: TestClient) -> None:
    assert app_client.post("/api/v1/extraction/parse", json={"text": "   "}).status_code == 422
    assert app_client.post("/api/v1/extraction/parse", json={"text": "x" * 700}).status_code == 422
