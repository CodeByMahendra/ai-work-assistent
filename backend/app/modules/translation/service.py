from __future__ import annotations

from app.config import Settings
from app.core.exceptions import ValidationAppError
from app.core.llm_client import GeminiClient
from app.core.model_config import get_module_model_config
from app.core.prompt_manager import PromptManager, RenderedPrompt
from app.modules.translation.schemas import (
    LanguageOperation,
    TranslationGeneratedOutput,
    TranslationRequest,
    TranslationResponse,
)


def _build_language_guidance(source_language: str, target_language: str) -> str:
    src = source_language.lower()
    tgt = target_language.lower()

    if "hinglish" in tgt:
        return (
            "Special guidance: Write natural, conversational Hinglish using the Latin (Roman) alphabet, "
            "blending everyday Hindi grammar/phrases with commonly used English words.\n"
        )
    if "hinglish" in src:
        return (
            "Special guidance: The input is Hinglish (Hindi written in Roman script mixed with English). "
            "Interpret colloquial expressions accurately before translating.\n"
        )
    if "hindi" in tgt:
        return (
            "Special guidance: Write natural, accurate Hindi in Devanagari script, keeping "
            "proper nouns and technical terms intelligible.\n"
        )
    return ""


class TranslationService:
    """Business logic for translation, Hinglish conversion, grammar correction, improvement, and tone conversion."""

    def __init__(
        self,
        llm_client: GeminiClient,
        prompt_manager: PromptManager,
        settings: Settings,
    ) -> None:
        self._llm_client = llm_client
        self._prompt_manager = prompt_manager
        self._settings = settings

    def _validate_limits(self, request: TranslationRequest) -> None:
        max_len = self._settings.translation_max_input_length
        if len(request.text) > max_len:
            raise ValidationAppError(
                message=f"Input 'text' exceeds maximum allowed length of {max_len} characters.",
                details={"field": "text", "max_length": max_len},
            )

    def _render_prompt(self, request: TranslationRequest) -> RenderedPrompt:
        preserve_str = "true" if request.preserve_formatting else "false"
        source_lang = request.source_language or "Auto-detect"

        if request.operation == LanguageOperation.TRANSLATE:
            target_lang = request.target_language or "Hindi"
            guidance = _build_language_guidance(source_lang, target_lang)
            return self._prompt_manager.render(
                "language_translate",
                {
                    "source_language": source_lang,
                    "target_language": target_lang,
                    "language_guidance": guidance,
                    "preserve_formatting": preserve_str,
                    "text": request.text,
                },
            )

        if request.operation == LanguageOperation.GRAMMAR_CORRECTION:
            return self._prompt_manager.render(
                "language_grammar",
                {
                    "source_language": source_lang,
                    "preserve_formatting": preserve_str,
                    "text": request.text,
                },
            )

        if request.operation == LanguageOperation.SENTENCE_IMPROVEMENT:
            return self._prompt_manager.render(
                "language_improve",
                {
                    "source_language": source_lang,
                    "tone_preference": request.tone.value if request.tone else "clear and natural",
                    "preserve_formatting": preserve_str,
                    "text": request.text,
                },
            )

        return self._prompt_manager.render(
            "language_tone",
            {
                "tone": request.tone.value if request.tone else "professional",
                "source_language": source_lang,
                "preserve_formatting": preserve_str,
                "text": request.text,
            },
        )

    async def process_translation(self, request: TranslationRequest) -> TranslationResponse:
        """Execute the requested language operation and return structured output."""
        self._validate_limits(request)
        rendered = self._render_prompt(request)

        model_config = get_module_model_config(
            self._settings,
            "translation",
            temperature=request.temperature,
            max_output_tokens=request.max_output_tokens,
        )

        llm_result = await self._llm_client.generate_structured_response(
            contents=rendered.user_prompt,
            response_schema=TranslationGeneratedOutput,
            system_instruction=rendered.system_prompt,
            model_config=model_config,
        )

        output = llm_result.parsed
        return TranslationResponse(
            success=True,
            result=output.result.strip(),
            operation=request.operation,
            source_language=request.source_language,
            target_language=(
                request.target_language if request.operation == LanguageOperation.TRANSLATE else None
            ),
            tone=request.tone,
            detected_language=output.detected_language,
            notes=output.notes,
            model=llm_result.model,
            usage=llm_result.usage,
        )
