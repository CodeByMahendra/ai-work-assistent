from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import UsageInfo


class DocumentOperation(str, Enum):
    """Supported direct-context document analysis operations."""

    SUMMARIZE = "summarize"
    EXPLAIN = "explain"
    KEY_POINTS = "key_points"
    ACTION_ITEMS = "action_items"
    EXTRACT_INFORMATION = "extract_information"
    ANSWER_QUESTIONS = "answer_questions"


class DocumentAnalyzeRequest(BaseModel):
    """Request payload for POST /api/v1/document/analyze."""

    content: str = Field(..., description="Document or text content processed directly in model context (not RAG).")
    operation: DocumentOperation = Field(
        default=DocumentOperation.SUMMARIZE,
        description="Analysis operation to execute.",
    )
    question: str | None = Field(
        default=None,
        max_length=1000,
        description="Question to answer strictly from the provided text (required for 'answer_questions').",
    )
    instructions: str | None = Field(
        default=None,
        max_length=1000,
        description="Optional focus instructions (e.g., audience, format, specific facts).",
    )
    model: str | None = Field(default=None, description="Optional allowlisted Gemini model name.")
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_output_tokens: int | None = Field(default=None, ge=1, le=8192)

    @field_validator("content")
    @classmethod
    def validate_content_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Document 'content' cannot be empty or whitespace.")
        return stripped

    @model_validator(mode="after")
    def validate_question_requirement(self) -> DocumentAnalyzeRequest:
        if self.operation == DocumentOperation.ANSWER_QUESTIONS:
            if not self.question or not self.question.strip():
                raise ValueError("'question' is required when operation is 'answer_questions'.")
            self.question = self.question.strip()
        elif self.question is not None:
            self.question = self.question.strip() or None
        return self


class DocumentGeneratedOutput(BaseModel):
    """Structured output enforced on Gemini document analysis responses."""

    result: str = Field(..., description="Primary summary, explanation, or grounded answer.")
    items: list[str] = Field(
        default_factory=list,
        description="Structured list of key points, action items, or extracted facts.",
    )
    limitations: list[str] = Field(
        default_factory=list,
        description="Missing details, ambiguities, or source-text limitations.",
    )


class DocumentAnalyzeResponse(BaseModel):
    """Response payload for POST /api/v1/document/analyze."""

    success: bool = Field(default=True)
    operation: DocumentOperation
    result: str
    items: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    processing_mode: str = Field(
        default="direct_context",
        description="Always direct context-based processing; no RAG, embeddings, or vector DB.",
    )
    input_chars: int
    estimated_input_tokens: int
    input_tokens_are_estimated: bool = True
    model: str
    usage: UsageInfo | None = None
    usage_is_estimated: bool = False
