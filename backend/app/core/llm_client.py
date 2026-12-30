from __future__ import annotations

import asyncio
import random
import time
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.config import Settings, get_settings
from app.core.cost_tracker import CostEstimate, CostTracker, get_cost_tracker
from app.core.exceptions import (
    ConfigurationError,
    LLMRateLimitError,
    LLMResponseParseError,
    LLMServiceError,
    LLMTimeoutError,
)
from app.core.logging_config import get_logger
from app.core.model_config import ModelGenerationConfig, get_default_model_config
from app.core.token_tracker import (
    TokenUsageTracker,
    estimate_tokens,
    get_token_tracker,
    resolve_token_usage,
)
from app.schemas.common import UsageInfo
from app.utils.response_formatter import extract_usage_info

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)

_RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503})


@dataclass(frozen=True, slots=True)
class LLMMessage:
    """Provider-agnostic chat turn used for multi-turn Gemini calls."""

    role: str  # "user" or "model"
    content: str


@dataclass(frozen=True, slots=True)
class WebSource:
    """Web citation returned by Gemini Google Search grounding."""

    title: str
    url: str


@dataclass(frozen=True, slots=True)
class LLMResponse:
    """Normalized text response returned by GeminiClient.generate_response."""

    text: str
    model: str
    usage: UsageInfo | None = None
    usage_is_estimated: bool = False
    estimated_cost: CostEstimate | None = None
    latency_ms: float = 0.0
    web_sources: list[WebSource] = field(default_factory=list)
    search_queries: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class StructuredLLMResponse(Generic[T]):
    """Normalized structured response returned by GeminiClient.generate_structured_response."""

    parsed: T
    raw_text: str
    model: str
    usage: UsageInfo | None = None
    usage_is_estimated: bool = False
    estimated_cost: CostEstimate | None = None
    latency_ms: float = 0.0


@dataclass(frozen=True, slots=True)
class StreamChunk:
    """Incremental chunk yielded by GeminiClient.stream_response."""

    text: str
    done: bool = False
    model: str = ""
    usage: UsageInfo | None = None
    usage_is_estimated: bool = False
    estimated_cost: CostEstimate | None = None
    web_sources: list[WebSource] = field(default_factory=list)
    search_queries: list[str] = field(default_factory=list)


def extract_grounding_sources(response: Any) -> tuple[list[WebSource], list[str]]:
    """Extract deduplicated web sources and search queries from Gemini grounding_metadata."""
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return [], []

    gm = getattr(candidates[0], "grounding_metadata", None)
    if gm is None:
        return [], []

    sources: list[WebSource] = []
    seen_urls: set[str] = set()
    for chunk in getattr(gm, "grounding_chunks", None) or []:
        web = getattr(chunk, "web", None)
        if web is None:
            continue
        uri = (getattr(web, "uri", None) or "").strip()
        if not uri or uri in seen_urls:
            continue
        seen_urls.add(uri)
        title = (getattr(web, "title", None) or uri).strip()
        sources.append(WebSource(title=title, url=uri))

    queries = [
        str(q).strip()
        for q in (getattr(gm, "web_search_queries", None) or [])
        if str(q).strip()
    ]
    return sources, queries


@dataclass(frozen=True, slots=True)
class ToolCallRequest:
    """Validated wrapper around a function call requested by Gemini."""

    name: str
    args: dict[str, Any]
    call_id: str | None = None


@dataclass(frozen=True, slots=True)
class ToolTurnResponse:
    """Response from a single Gemini turn that may request tool/function calls."""

    text: str
    function_calls: list[ToolCallRequest] = field(default_factory=list)
    model_content: Any = None
    model: str = ""
    usage: UsageInfo | None = None


def _build_gemini_contents(
    contents: str | Sequence[LLMMessage] | list[Any],
) -> str | list[Any]:
    if isinstance(contents, str):
        return contents

    built: list[Any] = []
    for item in contents:
        if isinstance(item, LLMMessage):
            built.append(
                types.Content(
                    role=item.role,
                    parts=[types.Part.from_text(text=item.content)],
                )
            )
        else:
            built.append(item)
    return built


def _prompt_text_for_estimate(contents: str | Sequence[LLMMessage] | list[Any], system_instruction: str | None) -> str:
    parts: list[str] = []
    if system_instruction:
        parts.append(system_instruction)
    if isinstance(contents, str):
        parts.append(contents)
    else:
        for item in contents:
            if isinstance(item, LLMMessage):
                parts.append(item.content)
            elif hasattr(item, "parts") and item.parts:
                for p in item.parts:
                    t = getattr(p, "text", None)
                    if t:
                        parts.append(t)
    return "\n".join(parts)


class GeminiClient:
    """Reusable async wrapper around the official google-genai SDK."""

    def __init__(
        self,
        settings: Settings,
        *,
        token_tracker: TokenUsageTracker | None = None,
        cost_tracker: CostTracker | None = None,
    ) -> None:
        self._settings = settings
        self._client: genai.Client | None = None
        self._lock = asyncio.Lock()
        self._token_tracker = token_tracker or get_token_tracker()
        self._cost_tracker = cost_tracker or get_cost_tracker(settings)

    @property
    def is_configured(self) -> bool:
        """Return True when a Gemini API key is configured in settings."""
        return self._settings.has_gemini_api_key

    async def _get_sdk_client(self) -> genai.Client:
        """Lazily initialize and reuse a single google-genai Client instance."""
        if not self.is_configured:
            raise ConfigurationError(
                "Gemini API key is not configured. Set GEMINI_API_KEY in backend/.env."
            )

        if self._client is not None:
            return self._client

        async with self._lock:
            if self._client is None:
                api_key = self._settings.gemini_api_key.get_secret_value().strip()
                timeout_ms = int(self._settings.gemini_timeout_seconds * 1000)
                self._client = genai.Client(
                    api_key=api_key,
                    http_options=types.HttpOptions(timeout=timeout_ms),
                )
                logger.info(
                    "Initialized reusable Gemini client (model=%s, timeout=%.1fs)",
                    self._settings.gemini_model,
                    self._settings.gemini_timeout_seconds,
                )
        return self._client

    async def close(self) -> None:
        """Release underlying HTTP resources on application shutdown."""
        if self._client is None:
            return

        client = self._client
        self._client = None
        aio_client = getattr(client, "aio", None)
        if aio_client is not None and hasattr(aio_client, "aclose"):
            try:
                await aio_client.aclose()
            except Exception as exc:  # pragma: no cover - defensive cleanup
                logger.warning("Error closing async Gemini client: %s", type(exc).__name__)
        if hasattr(client, "close"):
            try:
                client.close()
            except Exception as exc:  # pragma: no cover - defensive cleanup
                logger.warning("Error closing Gemini client: %s", type(exc).__name__)
        logger.info("Gemini client closed.")

    def _build_generation_config(
        self,
        model_config: ModelGenerationConfig,
        system_instruction: str | None = None,
        response_schema: type[BaseModel] | None = None,
        tools: list[types.Tool] | None = None,
    ) -> types.GenerateContentConfig:
        config_kwargs: dict[str, object] = {
            "temperature": model_config.temperature,
            "top_p": model_config.top_p,
            "max_output_tokens": model_config.max_output_tokens,
        }
        if system_instruction and system_instruction.strip():
            config_kwargs["system_instruction"] = system_instruction.strip()
        if response_schema is not None:
            config_kwargs["response_mime_type"] = "application/json"
            config_kwargs["response_schema"] = response_schema
        if tools:
            config_kwargs["tools"] = tools
        return types.GenerateContentConfig(**config_kwargs)

    def _record_usage(
        self,
        *,
        module: str,
        model: str,
        provider_usage: UsageInfo | None,
        prompt_text: str,
        output_text: str,
        latency_ms: float,
    ) -> tuple[UsageInfo, bool, CostEstimate]:
        resolved = resolve_token_usage(
            provider_usage,
            prompt_text=prompt_text,
            output_text=output_text,
        )
        cost = self._cost_tracker.estimate_cost(
            model=model,
            prompt_tokens=resolved.prompt_tokens,
            completion_tokens=resolved.completion_tokens,
        )
        self._token_tracker.record(
            module=module,
            model=model,
            usage=resolved,
            latency_ms=latency_ms,
            cost=cost,
        )
        return resolved.to_usage_info(), resolved.is_estimated, cost

    def _compute_backoff_delay(self, attempt: int) -> float:
        base = self._settings.gemini_retry_base_delay_seconds
        cap = self._settings.gemini_retry_max_delay_seconds
        raw_delay = min(cap, base * (2 ** attempt))
        jitter = random.uniform(0.0, raw_delay * 0.25)
        return min(cap, raw_delay + jitter)

    async def _invoke_generate_content(
        self,
        *,
        contents: str | Sequence[LLMMessage] | list[Any],
        model_config: ModelGenerationConfig,
        system_instruction: str | None = None,
        response_schema: type[BaseModel] | None = None,
        tools: list[types.Tool] | None = None,
        operation: str = "text",
    ):
        client = await self._get_sdk_client()
        gemini_contents = _build_gemini_contents(contents)
        gen_config = self._build_generation_config(
            model_config=model_config,
            system_instruction=system_instruction,
            response_schema=response_schema,
            tools=tools,
        )

        max_retries = self._settings.gemini_max_retries
        start = time.perf_counter()

        for attempt in range(max_retries + 1):
            try:
                response = await asyncio.wait_for(
                    client.aio.models.generate_content(
                        model=model_config.model,
                        contents=gemini_contents,
                        config=gen_config,
                    ),
                    timeout=model_config.timeout_seconds,
                )
                elapsed_ms = (time.perf_counter() - start) * 1000
                usage = extract_usage_info(getattr(response, "usage_metadata", None))
                logger.info(
                    "Gemini %s call succeeded (model=%s, latency=%.1fms, total_tokens=%s, attempt=%d)",
                    operation,
                    model_config.model,
                    elapsed_ms,
                    usage.total_tokens if usage else "n/a",
                    attempt + 1,
                )
                return response, usage, elapsed_ms
            except asyncio.TimeoutError as exc:
                elapsed_ms = (time.perf_counter() - start) * 1000
                logger.error(
                    "Gemini %s request timed out after %.1fms (model=%s, timeout=%.1fs)",
                    operation,
                    elapsed_ms,
                    model_config.model,
                    model_config.timeout_seconds,
                )
                raise LLMTimeoutError() from exc
            except genai_errors.APIError as exc:
                status_code = getattr(exc, "code", None)
                if status_code in _RETRYABLE_STATUS_CODES and attempt < max_retries:
                    delay = self._compute_backoff_delay(attempt)
                    logger.warning(
                        "Transient Gemini API error (status=%s) on attempt %d/%d; retrying in %.2fs",
                        status_code,
                        attempt + 1,
                        max_retries + 1,
                        delay,
                    )
                    await asyncio.sleep(delay)
                    continue

                elapsed_ms = (time.perf_counter() - start) * 1000
                logger.error(
                    "Gemini API error during %s call after %.1fms (model=%s, status=%s)",
                    operation,
                    elapsed_ms,
                    model_config.model,
                    status_code,
                )
                if status_code == 429:
                    if "+search" in operation:
                        raise LLMRateLimitError(
                            message=(
                                "Google Search grounding quota is exhausted on your current Gemini API plan "
                                "(HTTP 429). Disable Web Search or enable billing/quota in Google AI Studio."
                            )
                        ) from exc
                    raise LLMRateLimitError() from exc
                if status_code == 504:
                    raise LLMTimeoutError() from exc
                if status_code in (401, 403):
                    raise LLMServiceError(
                        message="AI service authentication failed. Please verify server configuration."
                    ) from exc
                if status_code == 404:
                    raise LLMServiceError(
                        message=(
                            f"Configured model '{model_config.model}' is unavailable for this API key. "
                            "Update GEMINI_MODEL in backend/.env (e.g., gemini-3.5-flash-lite)."
                        )
                    ) from exc
                raise LLMServiceError(
                    message="The AI service failed to process your request. Please try again."
                ) from exc
            except Exception as exc:
                elapsed_ms = (time.perf_counter() - start) * 1000
                logger.error(
                    "Unexpected error during Gemini %s call after %.1fms (model=%s, error=%s)",
                    operation,
                    elapsed_ms,
                    model_config.model,
                    type(exc).__name__,
                )
                raise LLMServiceError(
                    message="An unexpected error occurred while contacting the AI service."
                ) from exc

        raise LLMServiceError()  # pragma: no cover

    async def count_tokens(
        self,
        contents: str | Sequence[LLMMessage],
        *,
        model: str | None = None,
    ) -> tuple[int, bool]:
        """Count tokens via Gemini when configured/available, else return (estimate, True)."""
        prompt_text = _prompt_text_for_estimate(contents, None)
        if not self.is_configured:
            return estimate_tokens(prompt_text), True

        try:
            client = await self._get_sdk_client()
            result = await asyncio.wait_for(
                client.aio.models.count_tokens(
                    model=model or self._settings.gemini_model,
                    contents=_build_gemini_contents(contents),
                ),
                timeout=min(10.0, self._settings.gemini_timeout_seconds),
            )
            total = getattr(result, "total_tokens", None)
            if isinstance(total, int) and total >= 0:
                return total, False
        except Exception as exc:
            logger.warning("Gemini count_tokens failed (%s); falling back to estimate.", type(exc).__name__)
        return estimate_tokens(prompt_text), True

    async def generate_response(
        self,
        contents: str | Sequence[LLMMessage],
        *,
        system_instruction: str | None = None,
        model_config: ModelGenerationConfig | None = None,
        module: str = "general",
        enable_web_search: bool = False,
    ) -> LLMResponse:
        """Generate a standard text response from Gemini, optionally grounded with Google Search."""
        effective_config = model_config or get_default_model_config(self._settings)
        tools = [types.Tool(google_search=types.GoogleSearch())] if enable_web_search else None
        response, provider_usage, elapsed_ms = await self._invoke_generate_content(
            contents=contents,
            model_config=effective_config,
            system_instruction=system_instruction,
            tools=tools,
            operation=f"{module}:text{'+search' if enable_web_search else ''}",
        )

        text = getattr(response, "text", None)
        if not text or not text.strip():
            raise LLMServiceError(
                message="The AI service returned an empty response. Please try rephrasing your request."
            )

        cleaned = text.strip()
        web_sources, search_queries = extract_grounding_sources(response) if enable_web_search else ([], [])
        usage, is_estimated, cost = self._record_usage(
            module=module,
            model=effective_config.model,
            provider_usage=provider_usage,
            prompt_text=_prompt_text_for_estimate(contents, system_instruction),
            output_text=cleaned,
            latency_ms=elapsed_ms,
        )

        return LLMResponse(
            text=cleaned,
            model=effective_config.model,
            usage=usage,
            usage_is_estimated=is_estimated,
            estimated_cost=cost,
            latency_ms=round(elapsed_ms, 2),
            web_sources=web_sources,
            search_queries=search_queries,
        )

    async def generate_structured_response(
        self,
        contents: str | Sequence[LLMMessage],
        response_schema: type[T],
        *,
        system_instruction: str | None = None,
        model_config: ModelGenerationConfig | None = None,
        module: str = "general",
    ) -> StructuredLLMResponse[T]:
        """Generate a JSON response validated against the given Pydantic schema."""
        effective_config = model_config or get_default_model_config(self._settings)
        response, provider_usage, elapsed_ms = await self._invoke_generate_content(
            contents=contents,
            model_config=effective_config,
            system_instruction=system_instruction,
            response_schema=response_schema,
            operation=f"{module}:structured:{response_schema.__name__}",
        )

        raw_text = (getattr(response, "text", None) or "").strip()
        parsed_obj = getattr(response, "parsed", None)

        validated: T | None = None
        if isinstance(parsed_obj, response_schema):
            validated = parsed_obj
            raw_text = raw_text or parsed_obj.model_dump_json()
        elif isinstance(parsed_obj, dict):
            try:
                validated = response_schema.model_validate(parsed_obj)
                raw_text = raw_text or validated.model_dump_json()
            except ValidationError as exc:
                logger.error(
                    "Structured output dict failed schema validation (%s)",
                    response_schema.__name__,
                )
                raise LLMResponseParseError() from exc
        else:
            if not raw_text:
                raise LLMServiceError(
                    message="The AI service returned an empty structured response."
                )
            try:
                validated = response_schema.model_validate_json(raw_text)
            except ValidationError as exc:
                logger.error(
                    "Structured JSON output failed validation for schema %s",
                    response_schema.__name__,
                )
                raise LLMResponseParseError() from exc

        usage, is_estimated, cost = self._record_usage(
            module=module,
            model=effective_config.model,
            provider_usage=provider_usage,
            prompt_text=_prompt_text_for_estimate(contents, system_instruction),
            output_text=raw_text,
            latency_ms=elapsed_ms,
        )

        return StructuredLLMResponse(
            parsed=validated,
            raw_text=raw_text,
            model=effective_config.model,
            usage=usage,
            usage_is_estimated=is_estimated,
            estimated_cost=cost,
            latency_ms=round(elapsed_ms, 2),
        )

    async def generate_with_tools(
        self,
        contents: str | Sequence[LLMMessage] | list[Any],
        tools: list[types.Tool],
        *,
        system_instruction: str | None = None,
        model_config: ModelGenerationConfig | None = None,
        module: str = "tasks",
    ) -> ToolTurnResponse:
        """Execute a single Gemini turn with function-calling tool declarations."""
        effective_config = model_config or get_default_model_config(self._settings)
        response, provider_usage, elapsed_ms = await self._invoke_generate_content(
            contents=contents,
            model_config=effective_config,
            system_instruction=system_instruction,
            tools=tools,
            operation=f"{module}:tools",
        )

        raw_calls = getattr(response, "function_calls", None) or []
        calls: list[ToolCallRequest] = []
        for fc in raw_calls:
            fc_name = getattr(fc, "name", None)
            if not fc_name:
                continue
            fc_args = getattr(fc, "args", None) or {}
            fc_id = getattr(fc, "id", None)
            calls.append(
                ToolCallRequest(
                    name=str(fc_name),
                    args=dict(fc_args) if isinstance(fc_args, dict) else {},
                    call_id=str(fc_id) if fc_id else None,
                )
            )

        candidates = getattr(response, "candidates", None) or []
        model_content = getattr(candidates[0], "content", None) if candidates else None
        text = ""
        if not calls:
            text = (getattr(response, "text", None) or "").strip()

        usage, _, _ = self._record_usage(
            module=module,
            model=effective_config.model,
            provider_usage=provider_usage,
            prompt_text=_prompt_text_for_estimate(contents, system_instruction),
            output_text=text or str([c.name for c in calls]),
            latency_ms=elapsed_ms,
        )

        return ToolTurnResponse(
            text=text,
            function_calls=calls,
            model_content=model_content,
            model=effective_config.model,
            usage=usage,
        )

    async def stream_response(
        self,
        contents: str | Sequence[LLMMessage],
        *,
        system_instruction: str | None = None,
        model_config: ModelGenerationConfig | None = None,
        module: str = "chat",
        enable_web_search: bool = False,
    ) -> AsyncIterator[StreamChunk]:
        """Stream incremental text chunks from Gemini, optionally grounded with Google Search."""
        effective_config = model_config or get_default_model_config(self._settings)
        client = await self._get_sdk_client()
        gemini_contents = _build_gemini_contents(contents)
        tools = [types.Tool(google_search=types.GoogleSearch())] if enable_web_search else None
        gen_config = self._build_generation_config(
            model_config=effective_config,
            system_instruction=system_instruction,
            tools=tools,
        )

        start = time.perf_counter()
        collected_parts: list[str] = []
        last_provider_usage: UsageInfo | None = None
        collected_sources: list[WebSource] = []
        seen_urls: set[str] = set()
        collected_queries: list[str] = []

        try:
            stream = await asyncio.wait_for(
                client.aio.models.generate_content_stream(
                    model=effective_config.model,
                    contents=gemini_contents,
                    config=gen_config,
                ),
                timeout=effective_config.timeout_seconds,
            )
            async for chunk in stream:
                chunk_text = getattr(chunk, "text", None) or ""
                if chunk_text:
                    collected_parts.append(chunk_text)
                    yield StreamChunk(text=chunk_text, done=False, model=effective_config.model)

                chunk_usage = extract_usage_info(getattr(chunk, "usage_metadata", None))
                if chunk_usage is not None:
                    last_provider_usage = chunk_usage

                if enable_web_search:
                    srcs, qs = extract_grounding_sources(chunk)
                    for src in srcs:
                        if src.url not in seen_urls:
                            seen_urls.add(src.url)
                            collected_sources.append(src)
                    for q in qs:
                        if q not in collected_queries:
                            collected_queries.append(q)
        except asyncio.CancelledError:
            logger.info("Gemini stream cancelled by client (model=%s)", effective_config.model)
            raise
        except asyncio.TimeoutError as exc:
            raise LLMTimeoutError() from exc
        except genai_errors.APIError as exc:
            status_code = getattr(exc, "code", None)
            logger.error("Gemini stream API error (model=%s, status=%s)", effective_config.model, status_code)
            if status_code == 429:
                if enable_web_search:
                    raise LLMRateLimitError(
                        message=(
                            "Google Search grounding quota is exhausted on your current Gemini API plan "
                            "(HTTP 429). Disable Web Search or enable billing/quota in Google AI Studio."
                        )
                    ) from exc
                raise LLMRateLimitError() from exc
            if status_code == 504:
                raise LLMTimeoutError() from exc
            raise LLMServiceError(
                message="The AI streaming service encountered an error. Please try again."
            ) from exc
        except Exception as exc:
            logger.error("Unexpected error during Gemini stream: %s", type(exc).__name__)
            raise LLMServiceError(
                message="An unexpected error occurred while streaming from the AI service."
            ) from exc

        elapsed_ms = (time.perf_counter() - start) * 1000
        full_output = "".join(collected_parts)
        usage, is_estimated, cost = self._record_usage(
            module=module,
            model=effective_config.model,
            provider_usage=last_provider_usage,
            prompt_text=_prompt_text_for_estimate(contents, system_instruction),
            output_text=full_output,
            latency_ms=elapsed_ms,
        )
        yield StreamChunk(
            text="",
            done=True,
            model=effective_config.model,
            usage=usage,
            usage_is_estimated=is_estimated,
            estimated_cost=cost,
            web_sources=collected_sources,
            search_queries=collected_queries,
        )


_llm_client_instance: GeminiClient | None = None


def init_llm_client(settings: Settings | None = None) -> GeminiClient:
    """Create or return the singleton GeminiClient instance."""
    global _llm_client_instance
    if _llm_client_instance is None:
        _llm_client_instance = GeminiClient(settings or get_settings())
    return _llm_client_instance


def get_llm_client() -> GeminiClient:
    """FastAPI dependency returning the shared GeminiClient singleton."""
    return init_llm_client(get_settings())


async def shutdown_llm_client() -> None:
    """Close and reset the singleton GeminiClient instance."""
    global _llm_client_instance
    if _llm_client_instance is not None:
        await _llm_client_instance.close()
        _llm_client_instance = None
