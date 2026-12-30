from __future__ import annotations

from app.config import Settings
from app.core.exceptions import ValidationAppError
from app.core.guardrails import inspect_prompt_injection, wrap_untrusted_text
from app.core.llm_client import GeminiClient
from app.core.model_config import get_module_model_config
from app.core.prompt_manager import PromptManager
from app.modules.interview.schemas import (
    InterviewEvaluateRequest,
    InterviewEvaluateResponse,
    InterviewEvaluationOutput,
    InterviewGenerateRequest,
    InterviewGenerateResponse,
    InterviewQuestionsOutput,
)


class InterviewService:
    """Technical interview question generator and rubric-based answer evaluator."""

    def __init__(
        self,
        llm_client: GeminiClient,
        prompt_manager: PromptManager,
        settings: Settings,
    ) -> None:
        self._llm_client = llm_client
        self._prompt_manager = prompt_manager
        self._settings = settings

    async def generate_questions(
        self,
        request: InterviewGenerateRequest,
    ) -> InterviewGenerateResponse:
        rendered = self._prompt_manager.render(
            "interview_generate",
            {
                "num_questions": str(request.num_questions),
                "technology": request.technology.value,
                "difficulty": request.difficulty.value,
                "topic": request.topic or "General core concepts and real-world scenarios",
            },
        )
        model_config = get_module_model_config(
            self._settings,
            "interview",
            model=request.model,
            temperature=request.temperature,
            max_output_tokens=request.max_output_tokens,
        )

        llm_result = await self._llm_client.generate_structured_response(
            contents=rendered.user_prompt,
            response_schema=InterviewQuestionsOutput,
            system_instruction=rendered.system_prompt,
            model_config=model_config,
            module="interview",
        )

        return InterviewGenerateResponse(
            success=True,
            technology=request.technology,
            difficulty=request.difficulty,
            questions=llm_result.parsed.questions,
            model=llm_result.model,
            usage=llm_result.usage,
            usage_is_estimated=llm_result.usage_is_estimated,
        )

    async def evaluate_answer(
        self,
        request: InterviewEvaluateRequest,
    ) -> InterviewEvaluateResponse:
        max_len = self._settings.interview_max_answer_length
        if len(request.candidate_answer) > max_len:
            raise ValidationAppError(
                message=f"'candidate_answer' exceeds maximum allowed length of {max_len} characters.",
                details={"field": "candidate_answer", "max_length": max_len},
            )

        inspect_prompt_injection(request.candidate_answer)
        wrapped_answer = wrap_untrusted_text("CANDIDATE_ANSWER", request.candidate_answer)

        rendered = self._prompt_manager.render(
            "interview_evaluate",
            {
                "technology": request.technology.value,
                "difficulty": request.difficulty.value,
                "question": request.question,
                "wrapped_answer": wrapped_answer,
            },
        )
        model_config = get_module_model_config(
            self._settings,
            "interview",
            model=request.model,
            temperature=request.temperature if request.temperature is not None else 0.2,
            max_output_tokens=request.max_output_tokens,
        )

        llm_result = await self._llm_client.generate_structured_response(
            contents=rendered.user_prompt,
            response_schema=InterviewEvaluationOutput,
            system_instruction=rendered.system_prompt,
            model_config=model_config,
            module="interview",
        )

        output = llm_result.parsed
        # Compute authoritative rubric sum in backend code to guarantee transparent scoring.
        rubric_sum = (
            output.rubric.technical_accuracy
            + output.rubric.completeness
            + output.rubric.clarity_and_structure
            + output.rubric.practical_depth
        )

        return InterviewEvaluateResponse(
            success=True,
            technology=request.technology,
            difficulty=request.difficulty,
            rubric=output.rubric,
            overall_score=rubric_sum,
            verdict=output.verdict.strip(),
            strengths=output.strengths,
            weaknesses=output.weaknesses,
            improvement_suggestions=output.improvement_suggestions,
            model_answer=output.model_answer.strip(),
            model=llm_result.model,
            usage=llm_result.usage,
            usage_is_estimated=llm_result.usage_is_estimated,
        )
