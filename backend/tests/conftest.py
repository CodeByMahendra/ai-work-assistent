from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

# Ensure backend/ is importable regardless of the directory pytest is invoked from
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings, get_settings
from app.core.guardrails import get_rate_limiter
from app.core.llm_client import GeminiClient, get_llm_client
from app.core.prompt_manager import PromptManager
from app.core.token_tracker import get_token_tracker
from app.db import models  # noqa: F401
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        _env_file=None,
        app_name="AI Work Assistant Test",
        app_version="2.0.0-test",
        app_env="testing",
        log_level="WARNING",
        cors_origins="http://localhost:3000,http://localhost:5173",
        rate_limit_enabled=False,
        max_request_body_bytes=65536,
        gemini_api_key="test-fake-key-never-used",
        gemini_model="gemini-2.5-flash",
        gemini_allowed_models="gemini-2.5-flash,gemini-2.5-pro",
        gemini_timeout_seconds=15.0,
        gemini_max_retries=1,
        gemini_retry_base_delay_seconds=0.01,
        gemini_retry_max_delay_seconds=0.05,
        llm_pricing_json='{"gemini-2.5-flash":{"input_per_1m_usd":0.30,"output_per_1m_usd":2.50}}',
        chat_max_message_length=200,
        chat_max_history_messages=20,
        chat_max_history_item_length=150,
        chat_summarize_threshold_messages=6,
        chat_keep_recent_messages=2,
        email_max_input_length=300,
        translation_max_input_length=300,
        document_max_chars=500,
        document_max_estimated_tokens=150,
        decision_max_options=4,
        decision_max_input_length=800,
        interview_max_answer_length=400,
        extraction_max_input_length=600,
        database_url="sqlite:///:memory:",
    )


@pytest.fixture
def db_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def mock_llm_client() -> MagicMock:
    client = MagicMock(spec=GeminiClient)
    client.is_configured = True
    client.generate_response = AsyncMock()
    client.generate_structured_response = AsyncMock()
    client.generate_with_tools = AsyncMock()
    return client


@pytest.fixture
def prompt_manager() -> PromptManager:
    return PromptManager()


@pytest.fixture
def app_client(
    test_settings: Settings,
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    db_session: Session,
):
    get_rate_limiter().reset()
    get_token_tracker().reset()

    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_llm_client] = lambda: mock_llm_client
    app.dependency_overrides[get_db] = lambda: db_session
    from app.core.prompt_manager import get_prompt_manager

    app.dependency_overrides[get_prompt_manager] = lambda: prompt_manager
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
