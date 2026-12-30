from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import UsageInfo


class LanguageOperation(str, Enum):
    """Supported operations for the Language Assistant module."""

    TRANSLATE = "translate"
    GRAMMAR_CORRECTION = "grammar_correction"
    SENTENCE_IMPROVEMENT = "sentence_improvement"
    TONE_CONVERSION = "tone_conversion"


class LanguageTone(str, Enum):
    """Supported tone targets for tone conversion and sentence improvement."""

    PROFESSIONAL = "professional"
    FRIENDLY = "friendly"
    FORMAL = "formal"
    CASUAL = "casual"
    POLITE = "polite"
    CONCISE = "concise"


class TranslationRequest(BaseModel):
    """Request payload for POST /api/v1/translation."""

    text: str = Field(..., description="Input text to translate, correct, improve, or convert.")
    operation: LanguageOperation = Field(
        default=LanguageOperation.TRANSLATE,
        description="Language operation to perform.",
    )
    source_language: str | None = Field(
        default="English",
        max_length=60,
        description="Source language name (e.g., English, Hindi, Hinglish, Auto).",
    )
    target_language: str | None = Field(
        default="Hindi",
        max_length=60,
        description="Target language name (required when operation='translate').",
    )
    tone: LanguageTone | None = Field(
        default=None,
        description="Target tone (required for 'tone_conversion', optional for 'sentence_improvement').",
    )
    preserve_formatting: bool = Field(default=True)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_output_tokens: int | None = Field(default=None, ge=1, le=8192)

    @field_validator("text")
    @classmethod
    def validate_text_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Input 'text' cannot be empty or whitespace.")
        return stripped

    @model_validator(mode="after")
    def validate_operation_fields(self) -> TranslationRequest:
        if self.operation == LanguageOperation.TRANSLATE:
            if not self.source_language or not self.source_language.strip():
                raise ValueError("'source_language' is required when operation is 'translate'.")
            if not self.target_language or not self.target_language.strip():
                raise ValueError("'target_language' is required when operation is 'translate'.")
            self.source_language = self.source_language.strip()
            self.target_language = self.target_language.strip()
        elif self.operation == LanguageOperation.TONE_CONVERSION:
            if self.tone is None:
                raise ValueError("'tone' is required when operation is 'tone_conversion'.")
        return self


class TranslationGeneratedOutput(BaseModel):
    """Structured output schema enforced on the Gemini response."""

    result: str = Field(..., description="Translated, corrected, improved, or tone-converted text.")
    detected_language: str | None = Field(default=None)
    notes: str | None = Field(default=None)


class TranslationResponse(BaseModel):
    """Response payload for POST /api/v1/translation."""

    success: bool = Field(default=True)
    result: str
    operation: LanguageOperation
    source_language: str | None = None
    target_language: str | None = None
    tone: LanguageTone | None = None
    detected_language: str | None = None
    notes: str | None = None
    model: str
    usage: UsageInfo | None = None
