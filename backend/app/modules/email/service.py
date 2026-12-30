from __future__ import annotations

from app.config import Settings
from app.core.exceptions import ValidationAppError
from app.core.llm_client import GeminiClient
from app.core.model_config import get_module_model_config
from app.core.prompt_manager import PromptManager
from app.modules.email.schemas import (
    EmailAction,
    EmailGeneratedOutput,
    EmailRequest,
    EmailResponse,
)

_REWRITE_ACTION_INSTRUCTIONS: dict[EmailAction, str] = {
    EmailAction.REWRITE: "Rewrite the existing email so it is clearer, more polished, and matches the target tone.",
    EmailAction.IMPROVE_GRAMMAR: (
        "Correct all grammar, spelling, punctuation, and awkward phrasing in the existing email "
        "while preserving the original meaning and adopting the target tone."
    ),
    EmailAction.SHORTEN: (
        "Shorten the existing email to be concise and direct while keeping all essential information "
        "and matching the target tone."
    ),
    EmailAction.EXPAND: (
        "Expand the existing email with clear, helpful elaboration and smooth transitions while "
        "staying truthful to the provided facts and matching the target tone."
    ),
    EmailAction.CHANGE_TONE: (
        "Convert the tone of the existing email to the target tone while keeping the message, "
        "intent, and factual details unchanged."
    ),
}


class EmailService:
    """Business logic for generating, rewriting, and refining business emails."""

    def __init__(
        self,
        llm_client: GeminiClient,
        prompt_manager: PromptManager,
        settings: Settings,
    ) -> None:
        self._llm_client = llm_client
        self._prompt_manager = prompt_manager
        self._settings = settings

    def _validate_limits(self, request: EmailRequest) -> None:
        max_len = self._settings.email_max_input_length
        if request.prompt and len(request.prompt) > max_len:
            raise ValidationAppError(
                message=f"'prompt' exceeds maximum allowed length of {max_len} characters.",
                details={"field": "prompt", "max_length": max_len},
            )
        if request.existing_email and len(request.existing_email) > max_len:
            raise ValidationAppError(
                message=f"'existing_email' exceeds maximum allowed length of {max_len} characters.",
                details={"field": "existing_email", "max_length": max_len},
            )

    async def process_email(self, request: EmailRequest) -> EmailResponse:
        """Generate or revise an email and return structured JSON output."""
        self._validate_limits(request)

        common_vars = {
            "tone": request.tone.value,
            "recipient": request.recipient or "Not specified",
            "sender_name": request.sender_name or "Not specified",
            "subject_hint": request.subject_hint or "Generate an appropriate subject",
            "include_subject": "true" if request.include_subject else "false",
            "additional_context": request.additional_context or "None",
        }

        if request.action == EmailAction.GENERATE:
            rendered = self._prompt_manager.render(
                "email_generate",
                {
                    **common_vars,
                    "prompt": request.prompt or "",
                },
            )
        else:
            rendered = self._prompt_manager.render(
                "email_rewrite",
                {
                    **common_vars,
                    "action_instruction": _REWRITE_ACTION_INSTRUCTIONS[request.action],
                    "existing_email": request.existing_email or "",
                },
            )

        model_config = get_module_model_config(
            self._settings,
            "email",
            temperature=request.temperature,
            max_output_tokens=request.max_output_tokens,
        )

        llm_result = await self._llm_client.generate_structured_response(
            contents=rendered.user_prompt,
            response_schema=EmailGeneratedOutput,
            system_instruction=rendered.system_prompt,
            model_config=model_config,
        )

        output = llm_result.parsed
        subject = output.subject.strip() if request.include_subject else ""

        return EmailResponse(
            success=True,
            subject=subject,
            body=output.body.strip(),
            tone=output.tone.strip() or request.tone.value,
            action=request.action,
            model=llm_result.model,
            usage=llm_result.usage,
        )
