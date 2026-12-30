from __future__ import annotations

from app.config import Settings
from app.core.exceptions import ValidationAppError
from app.core.guardrails import inspect_prompt_injection, wrap_untrusted_text
from app.core.llm_client import GeminiClient
from app.core.model_config import get_module_model_config
from app.core.prompt_manager import PromptManager
from app.core.token_tracker import estimate_tokens
from app.modules.document.schemas import (
    DocumentAnalyzeRequest,
    DocumentAnalyzeResponse,
    DocumentGeneratedOutput,
    DocumentOperation,
)

_OPERATION_INSTRUCTIONS: dict[DocumentOperation, str] = {
    DocumentOperation.SUMMARIZE: (
        "Provide a clear, accurate executive summary in 'result' and concise highlights in 'items'."
    ),
    DocumentOperation.EXPLAIN: (
        "Provide a detailed, easy-to-follow explanation of the concepts and meaning in the text "
        "without introducing unsupported external facts."
    ),
    DocumentOperation.KEY_POINTS: (
        "Extract the most important points into 'items' and give a brief overview in 'result'."
    ),
    DocumentOperation.ACTION_ITEMS: (
        "Extract concrete action items, owners, and stated deadlines into 'items'. "
        "Do not invent owners or dates if missing."
    ),
    DocumentOperation.EXTRACT_INFORMATION: (
        "Extract important factual details (dates, metrics, names, requirements, constraints) "
        "into 'items' with a concise synthesis in 'result'."
    ),
    DocumentOperation.ANSWER_QUESTIONS: (
        "Answer the user's question strictly using the provided document text. "
        "If the document does not contain the answer, clearly state that it is not specified."
    ),
}


class DocumentService:
    """Direct context-based document analyzer (never truncates silently; not RAG)."""

    def __init__(
        self,
        llm_client: GeminiClient,
        prompt_manager: PromptManager,
        settings: Settings,
    ) -> None:
        self._llm_client = llm_client
        self._prompt_manager = prompt_manager
        self._settings = settings

    def _validate_context_limits(self, content: str) -> tuple[int, int]:
        char_count = len(content)
        max_chars = self._settings.document_max_chars
        if char_count > max_chars:
            raise ValidationAppError(
                message=(
                    f"Document exceeds maximum allowed direct-context size of {max_chars} characters "
                    f"(received {char_count}). Content is never silently truncated; please split the document."
                ),
                details={
                    "field": "content",
                    "received_chars": char_count,
                    "max_chars": max_chars,
                    "processing_mode": "direct_context",
                },
            )

        est_tokens = estimate_tokens(content)
        max_tokens = self._settings.document_max_estimated_tokens
        if est_tokens > max_tokens:
            raise ValidationAppError(
                message=(
                    f"Document exceeds maximum estimated context budget of {max_tokens} tokens "
                    f"(estimated {est_tokens}). Please submit a shorter excerpt."
                ),
                details={
                    "field": "content",
                    "estimated_tokens": est_tokens,
                    "max_estimated_tokens": max_tokens,
                    "processing_mode": "direct_context",
                },
            )
        return char_count, est_tokens

    async def analyze_document(self, request: DocumentAnalyzeRequest) -> DocumentAnalyzeResponse:
        """Analyze user-provided text directly in the Gemini context window."""
        char_count, est_tokens = self._validate_context_limits(request.content)
        inspect_prompt_injection(request.content)

        wrapped_doc = wrap_untrusted_text("DOCUMENT", request.content)
        rendered = self._prompt_manager.render(
            "document_analyze",
            {
                "operation": request.operation.value,
                "operation_instruction": _OPERATION_INSTRUCTIONS[request.operation],
                "question": request.question or "None",
                "instructions": request.instructions or "None",
                "wrapped_document": wrapped_doc,
            },
        )

        model_config = get_module_model_config(
            self._settings,
            "document",
            model=request.model,
            temperature=request.temperature,
            max_output_tokens=request.max_output_tokens,
        )

        llm_result = await self._llm_client.generate_structured_response(
            contents=rendered.user_prompt,
            response_schema=DocumentGeneratedOutput,
            system_instruction=rendered.system_prompt,
            model_config=model_config,
            module="document",
        )

        output = llm_result.parsed
        return DocumentAnalyzeResponse(
            success=True,
            operation=request.operation,
            result=output.result.strip(),
            items=output.items,
            limitations=output.limitations,
            processing_mode="direct_context",
            input_chars=char_count,
            estimated_input_tokens=est_tokens,
            input_tokens_are_estimated=True,
            model=llm_result.model,
            usage=llm_result.usage,
            usage_is_estimated=llm_result.usage_is_estimated,
        )
