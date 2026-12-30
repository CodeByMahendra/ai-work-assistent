from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import UsageInfo


class InterviewTechnology(str, Enum):
    """Supported technical interview domains."""

    PYTHON = "Python"
    JAVASCRIPT = "JavaScript"
    REACT = "React"
    NODE_JS = "Node.js"
    EXPRESS_JS = "Express.js"
    SQL = "SQL"
    FASTAPI = "FastAPI"
    LLM_ENGINEERING = "LLM Engineering"


class InterviewDifficulty(str, Enum):
    """Interview question difficulty levels."""

    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    SENIOR = "senior"


class InterviewGenerateRequest(BaseModel):
    """Request payload for POST /api/v1/interview/generate."""

    technology: InterviewTechnology
    difficulty: InterviewDifficulty = Field(default=InterviewDifficulty.INTERMEDIATE)
    num_questions: int = Field(default=3, ge=1, le=10)
    topic: str | None = Field(default=None, max_length=200)
    model: str | None = Field(default=None)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_output_tokens: int | None = Field(default=None, ge=1, le=8192)


class InterviewQuestionItem(BaseModel):
    """A single generated interview question."""

    question: str
    difficulty: str
    expected_focus_points: list[str] = Field(default_factory=list)
    hint: str | None = None


class InterviewQuestionsOutput(BaseModel):
    """Structured question set enforced on Gemini output."""

    questions: list[InterviewQuestionItem]


class InterviewGenerateResponse(BaseModel):
    """Response payload for POST /api/v1/interview/generate."""

    success: bool = Field(default=True)
    technology: InterviewTechnology
    difficulty: InterviewDifficulty
    questions: list[InterviewQuestionItem]
    model: str
    usage: UsageInfo | None = None
    usage_is_estimated: bool = False


class InterviewEvaluateRequest(BaseModel):
    """Request payload for POST /api/v1/interview/evaluate."""

    technology: InterviewTechnology
    difficulty: InterviewDifficulty = Field(default=InterviewDifficulty.INTERMEDIATE)
    question: str = Field(..., max_length=1500)
    candidate_answer: str = Field(...)
    model: str | None = Field(default=None)
    temperature: float | None = Field(default=None, ge=0.0, le=2.0)
    max_output_tokens: int | None = Field(default=None, ge=1, le=8192)

    @field_validator("question", "candidate_answer")
    @classmethod
    def validate_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace.")
        return stripped


class RubricBreakdown(BaseModel):
    """Transparent 100-point scoring rubric for candidate answers."""

    technical_accuracy: int = Field(..., ge=0, le=30, description="0 to 30 points")
    completeness: int = Field(..., ge=0, le=25, description="0 to 25 points")
    clarity_and_structure: int = Field(..., ge=0, le=20, description="0 to 20 points")
    practical_depth: int = Field(..., ge=0, le=25, description="0 to 25 points")


class InterviewEvaluationOutput(BaseModel):
    """Structured evaluation enforced on Gemini output."""

    rubric: RubricBreakdown
    overall_score: int = Field(..., ge=0, le=100)
    verdict: str
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    improvement_suggestions: list[str] = Field(default_factory=list)
    model_answer: str


class InterviewEvaluateResponse(BaseModel):
    """Response payload for POST /api/v1/interview/evaluate."""

    success: bool = Field(default=True)
    technology: InterviewTechnology
    difficulty: InterviewDifficulty
    rubric: RubricBreakdown
    overall_score: int = Field(..., ge=0, le=100)
    verdict: str
    strengths: list[str]
    weaknesses: list[str]
    improvement_suggestions: list[str]
    model_answer: str
    model: str
    usage: UsageInfo | None = None
    usage_is_estimated: bool = False
