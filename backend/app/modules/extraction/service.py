from __future__ import annotations

from app.config import Settings
from app.core.exceptions import ValidationAppError
from app.core.guardrails import inspect_prompt_injection, wrap_untrusted_text
from app.core.llm_client import GeminiClient
from app.core.model_config import get_module_model_config
from app.core.prompt_manager import PromptManager
from app.modules.extraction.schemas import (
    DEFAULT_EXTRACTION_FIELDS,
    ExtractedEntities,
    ExtractionParseRequest,
    ExtractionParseResponse,
)


class ExtractionService:
    """High-precision structured entity extractor using Gemini structured JSON output."""

    def __init__(
        self,
        llm_client: GeminiClient,
        prompt_manager: PromptManager,
        settings: Settings,
    ) -> None:
        self._llm_client = llm_client
        self._prompt_manager = prompt_manager
        self._settings = settings

    async def parse_text(self, request: ExtractionParseRequest) -> ExtractionParseResponse:
        max_len = self._settings.extraction_max_input_length
        if len(request.text) > max_len:
            raise ValidationAppError(
                message=f"Input 'text' exceeds maximum allowed length of {max_len} characters.",
                details={"field": "text", "max_length": max_len},
            )

        inspect_prompt_injection(request.text)
        requested_fields = request.fields if request.fields else DEFAULT_EXTRACTION_FIELDS
        wrapped_text = wrap_untrusted_text("SOURCE_TEXT", request.text)

        rendered = self._prompt_manager.render(
            "extraction_parse",
            {
                "requested_fields": ", ".join(requested_fields),
                "wrapped_text": wrapped_text,
            },
        )
        model_config = get_module_model_config(
            self._settings,
            "extraction",
            model=request.model,
            temperature=request.temperature,
            max_output_tokens=request.max_output_tokens,
        )

        llm_result = await self._llm_client.generate_structured_response(
            contents=rendered.user_prompt,
            response_schema=ExtractedEntities,
            system_instruction=rendered.system_prompt,
            model_config=model_config,
            module="extraction",
        )

        return ExtractionParseResponse(
            success=True,
            data=llm_result.parsed,
            model=llm_result.model,
            usage=llm_result.usage,
            usage_is_estimated=llm_result.usage_is_estimated,
        )
