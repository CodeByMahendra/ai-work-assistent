from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import UsageInfo

DEFAULT_EXTRACTION_FIELDS = [
    "names",
    "emails",
    "phone_numbers",
    "dates",
    "amounts",
    "organizations",
    "tasks",
    "important_entities",
]


class ExtractionParseRequest(BaseModel):
    """Request payload for POST /api/v1/extraction/parse."""

    text: str = Field(..., description="Unstructured input text to extract entities from.")
    fields: list[str] | None = Field(
        default=None,
        description="Optional subset of entity types to extract; defaults to all supported entities.",
    )
    model: str | None = Field(default=None)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_output_tokens: int | None = Field(default=None, ge=1, le=8192)

    @field_validator("text")
    @classmethod
    def validate_text_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Input 'text' cannot be empty or whitespace.")
        return stripped


class ExtractedEntities(BaseModel):
    """Strict structured output schema enforced on Gemini data extraction."""

    names: list[str] = Field(default_factory=list)
    emails: list[str] = Field(default_factory=list)
    phone_numbers: list[str] = Field(default_factory=list)
    dates: list[str] = Field(default_factory=list)
    amounts: list[str] = Field(default_factory=list)
    organizations: list[str] = Field(default_factory=list)
    tasks: list[str] = Field(default_factory=list)
    important_entities: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(
        default_factory=list,
        description="Missing, ambiguous, or incomplete values that were not invented.",
    )


class ExtractionParseResponse(BaseModel):
    """Response payload for POST /api/v1/extraction/parse."""

    success: bool = Field(default=True)
    data: ExtractedEntities
    model: str
    usage: UsageInfo | None = None
    usage_is_estimated: bool = False
