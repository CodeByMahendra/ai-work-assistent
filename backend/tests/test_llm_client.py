from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel

from app.config import Settings
from app.core.exceptions import (
    LLMRateLimitError,
    LLMResponseParseError,
    LLMTimeoutError,
)
from app.core.llm_client import GeminiClient, LLMMessage


class SampleSchema(BaseModel):
    title: str
    count: int


def _make_fake_sdk_client(generate_content_mock: AsyncMock) -> MagicMock:
    sdk_client = MagicMock()
    sdk_client.aio = MagicMock()
    sdk_client.aio.models = MagicMock()
    sdk_client.aio.models.generate_content = generate_content_mock
    sdk_client.aio.aclose = AsyncMock()
    sdk_client.close = MagicMock()
    return sdk_client


async def test_gemini_client_generate_response_reuses_single_sdk_client(
    test_settings: Settings,
) -> None:
    fake_response = SimpleNamespace(
        text="  Hello from Gemini  ",
        usage_metadata=SimpleNamespace(
            prompt_token_count=5,
            candidates_token_count=4,
            total_token_count=9,
        ),
    )
    gen_mock = AsyncMock(return_value=fake_response)
    sdk_client = _make_fake_sdk_client(gen_mock)

    wrapper = GeminiClient(test_settings)
    wrapper._client = sdk_client

    r1 = await wrapper.generate_response(
        [LLMMessage(role="user", content="Hi"), LLMMessage(role="model", content="Hello")],
        system_instruction="Be concise.",
    )
    r2 = await wrapper.generate_response("Follow-up")

    assert r1.text == "Hello from Gemini"
    assert r1.usage is not None and r1.usage.total_tokens == 9
    assert r2.text == "Hello from Gemini"
    assert gen_mock.await_count == 2

    first_call_kwargs = gen_mock.call_args_list[0].kwargs
    assert isinstance(first_call_kwargs["contents"][0], types.Content)
    assert isinstance(first_call_kwargs["config"], types.GenerateContentConfig)
    assert first_call_kwargs["config"].system_instruction == "Be concise."

    await wrapper.close()
    assert wrapper._client is None


async def test_gemini_client_structured_response_parsed_and_json_fallback(
    test_settings: Settings,
) -> None:
    # 1. SDK returns response.parsed directly
    parsed_resp = SimpleNamespace(
        parsed=SampleSchema(title="Alpha", count=3),
        text='{"title": "Alpha", "count": 3}',
        usage_metadata=None,
    )
    gen_mock = AsyncMock(return_value=parsed_resp)
    wrapper = GeminiClient(test_settings)
    wrapper._client = _make_fake_sdk_client(gen_mock)

    result = await wrapper.generate_structured_response("prompt", SampleSchema)
    assert result.parsed.title == "Alpha"
    assert result.parsed.count == 3
    cfg = gen_mock.call_args.kwargs["config"]
    assert cfg.response_mime_type == "application/json"
    assert cfg.response_schema is SampleSchema

    # 2. SDK returns raw JSON text only (parsed is None)
    gen_mock.return_value = SimpleNamespace(
        parsed=None,
        text='{"title": "Beta", "count": 7}',
        usage_metadata=None,
    )
    result_fallback = await wrapper.generate_structured_response("prompt", SampleSchema)
    assert result_fallback.parsed.title == "Beta"
    assert result_fallback.parsed.count == 7

    # 3. Malformed JSON raises LLMResponseParseError
    gen_mock.return_value = SimpleNamespace(
        parsed=None,
        text='{"title": "Broken"}',
        usage_metadata=None,
    )
    with pytest.raises(LLMResponseParseError):
        await wrapper.generate_structured_response("prompt", SampleSchema)


async def test_gemini_client_maps_timeout_and_rate_limit(test_settings: Settings) -> None:
    gen_mock = AsyncMock(side_effect=asyncio.TimeoutError())
    wrapper = GeminiClient(test_settings)
    wrapper._client = _make_fake_sdk_client(gen_mock)

    with pytest.raises(LLMTimeoutError):
        await wrapper.generate_response("Hello")

    gen_mock.side_effect = genai_errors.APIError(429, {"error": {"message": "Quota exceeded"}})
    with pytest.raises(LLMRateLimitError):
        await wrapper.generate_response("Hello")


async def test_gemini_client_google_search_grounding_extracts_sources(
    test_settings: Settings,
) -> None:
    grounded_resp = SimpleNamespace(
        text="It is 26°C and sunny in Indore today.",
        usage_metadata=None,
        candidates=[
            SimpleNamespace(
                grounding_metadata=SimpleNamespace(
                    grounding_chunks=[
                        SimpleNamespace(
                            web=SimpleNamespace(title="Weather.com", uri="https://weather.example/indore")
                        ),
                        SimpleNamespace(
                            web=SimpleNamespace(title="Weather.com", uri="https://weather.example/indore")
                        ),
                        SimpleNamespace(
                            web=SimpleNamespace(title="IMD India", uri="https://mausam.example/indore")
                        ),
                    ],
                    web_search_queries=["Indore weather today"],
                )
            )
        ],
    )
    gen_mock = AsyncMock(return_value=grounded_resp)
    wrapper = GeminiClient(test_settings)
    wrapper._client = _make_fake_sdk_client(gen_mock)

    result = await wrapper.generate_response(
        "What is the weather in Indore today?",
        enable_web_search=True,
        module="chat",
    )
    assert "26°C" in result.text
    assert len(result.web_sources) == 2
    assert result.web_sources[0].title == "Weather.com"
    assert result.search_queries == ["Indore weather today"]
    cfg = gen_mock.call_args.kwargs["config"]
    assert cfg.tools is not None
    assert cfg.tools[0].google_search is not None

    # 429 during web search returns actionable grounding quota message
    gen_mock.side_effect = genai_errors.APIError(429, {"error": {"message": "Quota exceeded"}})
    with pytest.raises(LLMRateLimitError, match="Google Search grounding quota"):
        await wrapper.generate_response("Indore weather?", enable_web_search=True, module="chat")
