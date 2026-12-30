from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import UsageInfo


class EmailAction(str, Enum):
    """Supported email assistant operations."""

    GENERATE = "generate"
    REWRITE = "rewrite"
    IMPROVE_GRAMMAR = "improve_grammar"
    SHORTEN = "shorten"
    EXPAND = "expand"
    CHANGE_TONE = "change_tone"


class EmailTone(str, Enum):
    """Supported tones for generated and rewritten emails."""

    PROFESSIONAL = "professional"
    FRIENDLY = "friendly"
    FORMAL = "formal"
    CASUAL = "casual"


class EmailRequest(BaseModel):
    """Request payload for POST /api/v1/email/generate."""

    action: EmailAction = Field(
        default=EmailAction.GENERATE,
        description="Operation to perform on the email.",
    )
    tone: EmailTone = Field(
        default=EmailTone.PROFESSIONAL,
        description="Desired tone of the output email.",
    )
    prompt: str | None = Field(
        default=None,
        description="Instructions or key points (required when action='generate').",
    )
    existing_email: str | None = Field(
        default=None,
        description="Original email content (required for rewrite/grammar/shorten/expand/change_tone).",
    )
    recipient: str | None = Field(default=None, max_length=200)
    sender_name: str | None = Field(default=None, max_length=200)
    subject_hint: str | None = Field(default=None, max_length=300)
    include_subject: bool = Field(default=True)
    additional_context: str | None = Field(default=None, max_length=1500)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_output_tokens: int | None = Field(default=None, ge=1, le=8192)

    @model_validator(mode="after")
    def validate_action_inputs(self) -> EmailRequest:
        if self.action == EmailAction.GENERATE:
            if not self.prompt or not self.prompt.strip():
                raise ValueError("'prompt' is required when action is 'generate'.")
            self.prompt = self.prompt.strip()
        else:
            if not self.existing_email or not self.existing_email.strip():
                raise ValueError(
                    f"'existing_email' is required when action is '{self.action.value}'."
                )
            self.existing_email = self.existing_email.strip()

        if self.prompt is not None:
            self.prompt = self.prompt.strip() or None
        if self.existing_email is not None:
            self.existing_email = self.existing_email.strip() or None
        return self


class EmailGeneratedOutput(BaseModel):
    """Structured output schema enforced on the Gemini response."""

    subject: str = Field(..., description="Email subject line, or empty string if omitted.")
    body: str = Field(..., description="Complete email body.")
    tone: str = Field(..., description="Tone applied to the generated or revised email.")


class EmailResponse(BaseModel):
    """Response payload for POST /api/v1/email/generate."""

    success: bool = Field(default=True)
    subject: str
    body: str
    tone: str
    action: EmailAction
    model: str
    usage: UsageInfo | None = None
