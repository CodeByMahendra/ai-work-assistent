from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import UsageInfo


class DecisionAnalyzeRequest(BaseModel):
    """Request payload for POST /api/v1/decision/analyze."""

    question: str = Field(..., description="Decision or problem statement to analyze.")
    options: list[str] = Field(
        ...,
        min_length=2,
        description="At least two distinct options to compare.",
    )
    criteria: list[str] = Field(
        default_factory=list,
        description="Optional evaluation criteria (e.g., cost, scalability, time to market).",
    )
    context: str | None = Field(
        default=None,
        max_length=4000,
        description="Optional constraints, team context, or priorities.",
    )
    model: str | None = Field(default=None)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_output_tokens: int | None = Field(default=None, ge=1, le=8192)

    @field_validator("question")
    @classmethod
    def validate_question_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Decision 'question' cannot be empty.")
        return stripped

    @field_validator("options")
    @classmethod
    def clean_options(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item and item.strip()]
        if len(cleaned) < 2:
            raise ValueError("Provide at least two non-empty options to compare.")
        return cleaned


class DecisionGeneratedOutput(BaseModel):
    """Structured decision analysis returned by Gemini."""

    summary: str
    options: list[str]
    pros: dict[str, list[str]]
    cons: dict[str, list[str]]
    risks: list[str]
    recommendation: str
    considerations: list[str]


class DecisionAnalyzeResponse(BaseModel):
    """Response payload for POST /api/v1/decision/analyze."""

    success: bool = Field(default=True)
    summary: str
    options: list[str]
    pros: dict[str, list[str]]
    cons: dict[str, list[str]]
    risks: list[str]
    recommendation: str
    considerations: list[str]
    uncertainty_note: str = Field(
        default=(
            "This recommendation is analytical guidance based on the provided inputs and "
            "assumptions—not a guaranteed outcome. Validate critical assumptions before deciding."
        )
    )
    model: str
    usage: UsageInfo | None = None
    usage_is_estimated: bool = False
