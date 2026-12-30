from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.core.exceptions import LLMRateLimitError, LLMTimeoutError, ValidationAppError
from app.core.llm_client import LLMResponse
from app.core.prompt_manager import PromptManager
from app.modules.chat.schemas import ChatMessage, ChatRequest, ChatRole
from app.modules.chat.service import ChatService
from app.schemas.common import UsageInfo


@pytest.mark.asyncio
async def test_chat_service_handles_multi_turn_history_and_overrides(
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    mock_llm_client.generate_response.return_value = LLMResponse(
        text="You previously asked about Python.",
        model="gemini-2.5-flash",
        usage=UsageInfo(prompt_tokens=20, completion_tokens=8, total_tokens=28),
    )

    service = ChatService(mock_llm_client, prompt_manager, test_settings)
    request = ChatRequest(
        message="What did I just ask?",
        conversation_history=[
            ChatMessage(role="user", content="Tell me about Python."),
            ChatMessage(role="assistant", content="Python is a versatile language."),
        ],
        system_instruction="Be super brief.",
        temperature=0.3,
        max_output_tokens=256,
    )

    result = await service.generate_chat_reply(request)

    assert result.success is True
    assert result.response == "You previously asked about Python."
    assert result.model == "gemini-2.5-flash"
    assert result.usage is not None
    assert result.usage.total_tokens == 28

    mock_llm_client.generate_response.assert_awaited_once()
    call_kwargs = mock_llm_client.generate_response.call_args.kwargs
    contents = call_kwargs["contents"]
    assert len(contents) == 3
    assert contents[0].role == "user"
    assert contents[1].role == ChatRole.MODEL.value
    assert contents[2].role == "user"
    assert contents[2].content == "What did I just ask?"
    assert call_kwargs["system_instruction"] == "Be super brief."
    assert call_kwargs["model_config"].temperature == 0.3
    assert call_kwargs["model_config"].max_output_tokens == 256


@pytest.mark.asyncio
async def test_chat_service_enforces_message_length_limit(
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    service = ChatService(mock_llm_client, prompt_manager, test_settings)
    request = ChatRequest(message="x" * (test_settings.chat_max_message_length + 1))

    with pytest.raises(ValidationAppError, match="Message exceeds maximum allowed length"):
        await service.generate_chat_reply(request)


@pytest.mark.asyncio
async def test_chat_service_enforces_history_count_limit(
    mock_llm_client: MagicMock,
    prompt_manager: PromptManager,
    test_settings: Settings,
) -> None:
    service = ChatService(mock_llm_client, prompt_manager, test_settings)
    history = [
        ChatMessage(role="user", content=f"msg {i}")
        for i in range(test_settings.chat_max_history_messages + 1)
    ]
    request = ChatRequest(message="Hello", conversation_history=history)

    with pytest.raises(ValidationAppError, match="Conversation history exceeds maximum"):
        await service.generate_chat_reply(request)


def test_chat_endpoint_success(app_client: TestClient, mock_llm_client: MagicMock) -> None:
    mock_llm_client.generate_response.return_value = LLMResponse(
        text="Hello! How can I help you at work today?",
        model="gemini-2.5-flash",
        usage=UsageInfo(prompt_tokens=10, completion_tokens=9, total_tokens=19),
    )

    response = app_client.post(
        "/api/v1/chat",
        json={
            "message": "Hi there!",
            "conversation_history": [],
            "temperature": 0.5,
            "max_output_tokens": 512,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["response"] == "Hello! How can I help you at work today?"
    assert data["model"] == "gemini-2.5-flash"
    assert data["usage"]["total_tokens"] == 19


def test_chat_endpoint_validation_errors(app_client: TestClient) -> None:
    # Blank message
    resp_blank = app_client.post("/api/v1/chat", json={"message": "   "})
    assert resp_blank.status_code == 422
    assert resp_blank.json()["error"]["code"] == "VALIDATION_ERROR"

    # Invalid temperature
    resp_temp = app_client.post("/api/v1/chat", json={"message": "Hi", "temperature": 3.5})
    assert resp_temp.status_code == 422

    # Invalid role in history
    resp_role = app_client.post(
        "/api/v1/chat",
        json={
            "message": "Hi",
            "conversation_history": [{"role": "system_hacker", "content": "bad"}],
        },
    )
    assert resp_role.status_code == 422

    # Exceeds message length limit from settings
    resp_long = app_client.post("/api/v1/chat", json={"message": "a" * 250})
    assert resp_long.status_code == 422


def test_chat_endpoint_maps_llm_errors(app_client: TestClient, mock_llm_client: MagicMock) -> None:
    mock_llm_client.generate_response.side_effect = LLMTimeoutError()
    resp_timeout = app_client.post("/api/v1/chat", json={"message": "Hello"})
    assert resp_timeout.status_code == 504
    assert resp_timeout.json()["error"]["code"] == "LLM_TIMEOUT"

    mock_llm_client.generate_response.side_effect = LLMRateLimitError()
    resp_rate = app_client.post("/api/v1/chat", json={"message": "Hello"})
    assert resp_rate.status_code == 429
    assert resp_rate.json()["error"]["code"] == "LLM_RATE_LIMIT"
