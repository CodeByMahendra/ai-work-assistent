from __future__ import annotations

from app.config import Settings
from app.core.exceptions import ValidationAppError
from app.core.guardrails import inspect_prompt_injection
from app.core.llm_client import GeminiClient
from app.core.model_config import get_module_model_config
from app.core.prompt_manager import PromptManager
from app.modules.decision.schemas import (
    DecisionAnalyzeRequest,
    DecisionAnalyzeResponse,
    DecisionGeneratedOutput,
)


class DecisionService:
    """Structured trade-off and option comparison assistant."""

    def __init__(
        self,
        llm_client: GeminiClient,
        prompt_manager: PromptManager,
        settings: Settings,
    ) -> None:
        self._llm_client = llm_client
        self._prompt_manager = prompt_manager
        self._settings = settings

    def _validate_limits(self, request: DecisionAnalyzeRequest) -> None:
        if len(request.options) > self._settings.decision_max_options:
            raise ValidationAppError(
                message=(
                    f"Too many options ({len(request.options)}). "
                    f"Maximum allowed is {self._settings.decision_max_options}."
                ),
                details={"field": "options", "max_options": self._settings.decision_max_options},
            )

        total_chars = len(request.question) + len(request.context or "") + sum(len(o) for o in request.options)
        if total_chars > self._settings.decision_max_input_length:
            raise ValidationAppError(
                message=(
                    f"Decision input exceeds maximum length of "
                    f"{self._settings.decision_max_input_length} characters."
                ),
                details={"max_length": self._settings.decision_max_input_length},
            )

    async def analyze_decision(self, request: DecisionAnalyzeRequest) -> DecisionAnalyzeResponse:
        """Compare options and return structured pros, cons, risks, recommendation, and considerations."""
        self._validate_limits(request)
        inspect_prompt_injection(f"{request.question}\n{request.context or ''}")

        options_text = "\n".join(f"- {opt}" for opt in request.options)
        criteria_text = (
            "\n".join(f"- {c}" for c in request.criteria if c.strip())
            if request.criteria
            else "Use balanced engineering, cost, risk, and maintainability criteria."
        )

        rendered = self._prompt_manager.render(
            "decision_analyze",
            {
                "question": request.question,
                "options_text": options_text,
                "criteria_text": criteria_text,
                "context_text": request.context or "None provided",
            },
        )

        model_config = get_module_model_config(
            self._settings,
            "decision",
            model=request.model,
            temperature=request.temperature,
            max_output_tokens=request.max_output_tokens,
        )

        llm_result = await self._llm_client.generate_structured_response(
            contents=rendered.user_prompt,
            response_schema=DecisionGeneratedOutput,
            system_instruction=rendered.system_prompt,
            model_config=model_config,
            module="decision",
        )

        output = llm_result.parsed
        return DecisionAnalyzeResponse(
            success=True,
            summary=output.summary.strip(),
            options=output.options or request.options,
            pros=output.pros,
            cons=output.cons,
            risks=output.risks,
            recommendation=output.recommendation.strip(),
            considerations=output.considerations,
            model=llm_result.model,
            usage=llm_result.usage,
            usage_is_estimated=llm_result.usage_is_estimated,
        )
