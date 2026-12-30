from __future__ import annotations

import logging

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.core.llm_client import GeminiClient, get_llm_client
from app.core.logging_config import SensitiveDataFilter
from app.main import create_app


def test_health_check_returns_healthy(app_client: TestClient) -> None:
    response = app_client.get("/health")
    assert response.status_code == 200
    assert "X-Request-ID" in response.headers

    data = response.json()
    assert data["status"] == "healthy"
    assert data["app_name"] == "AI Work Assistant Test"
    assert data["version"] == "2.0.0-test"
    assert data["environment"] == "testing"
    assert data["gemini_configured"] is True
    assert data["gemini_model"] == "gemini-2.5-flash"
    assert "timestamp" in data


def test_health_check_reports_unconfigured_gemini() -> None:
    unconfigured = Settings(_env_file=None, gemini_api_key="", app_env="testing")
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: unconfigured
    app.dependency_overrides[get_llm_client] = lambda: GeminiClient(unconfigured)

    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["gemini_configured"] is False

        # Calling an LLM endpoint without an API key returns a clean 503
        chat_resp = client.post("/api/v1/chat", json={"message": "Hello"})
        assert chat_resp.status_code == 503
        body = chat_resp.json()
        assert body["success"] is False
        assert body["error"]["code"] == "CONFIGURATION_ERROR"


def test_unknown_route_uses_standard_error_envelope(app_client: TestClient) -> None:
    response = app_client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "HTTP_404"


def test_sensitive_data_filter_redacts_api_keys() -> None:
    secret = "AIzaSyFAKEKEY1234567890abcdefghij"
    log_filter = SensitiveDataFilter(secrets_to_redact=(secret,))
    record = logging.LogRecord(
        name="test",
        level=logging.ERROR,
        pathname=__file__,
        lineno=1,
        msg="Request failed with key %s and api_key=supersecretvalue",
        args=(secret,),
        exc_info=None,
    )
    assert log_filter.filter(record) is True
    rendered = record.getMessage()
    assert secret not in rendered
    assert "supersecretvalue" not in rendered
    assert "[REDACTED]" in rendered
