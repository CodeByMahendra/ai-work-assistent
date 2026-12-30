from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel

from app.modules.decision.schemas import DecisionGeneratedOutput
from app.modules.document.schemas import DocumentGeneratedOutput
from app.modules.email.schemas import EmailGeneratedOutput
from app.modules.extraction.schemas import ExtractedEntities
from app.modules.interview.schemas import InterviewEvaluationOutput
from app.modules.translation.schemas import TranslationGeneratedOutput


@dataclass(frozen=True, slots=True)
class EvaluationCase:
    """Deterministic evaluation test case for an AI Work Assistant module."""

    case_id: str
    module: str
    prompt_input: dict[str, Any]
    expected_keywords: tuple[str, ...] = field(default_factory=tuple)
    required_fields: tuple[str, ...] = field(default_factory=tuple)
    expected_schema: type[BaseModel] | None = None
    min_length: int = 10


DEFAULT_TEST_CASES: list[EvaluationCase] = [
    EvaluationCase(
        case_id="chat_summary_01",
        module="chat",
        prompt_input={"message": "List two benefits of FastAPI."},
        expected_keywords=("validation", "async"),
        min_length=20,
    ),
    EvaluationCase(
        case_id="email_generate_01",
        module="email",
        prompt_input={
            "action": "generate",
            "tone": "professional",
            "prompt": "Follow up on the project kickoff meeting.",
        },
        expected_keywords=("follow", "meeting"),
        required_fields=("subject", "body", "tone"),
        expected_schema=EmailGeneratedOutput,
        min_length=25,
    ),
    EvaluationCase(
        case_id="translation_hinglish_01",
        module="translation",
        prompt_input={
            "text": "Please send the report today.",
            "source_language": "English",
            "target_language": "Hinglish",
        },
        expected_keywords=("report",),
        required_fields=("result",),
        expected_schema=TranslationGeneratedOutput,
        min_length=10,
    ),
    EvaluationCase(
        case_id="document_action_items_01",
        module="document",
        prompt_input={
            "operation": "action_items",
            "content": "Maya will update the API docs by Friday. Rohan will run load tests Monday.",
        },
        expected_keywords=("maya", "rohan"),
        required_fields=("result", "items"),
        expected_schema=DocumentGeneratedOutput,
        min_length=20,
    ),
    EvaluationCase(
        case_id="decision_db_choice_01",
        module="decision",
        prompt_input={
            "question": "Choose a database for our SaaS MVP.",
            "options": ["PostgreSQL", "SQLite"],
        },
        expected_keywords=("postgresql", "sqlite"),
        required_fields=("summary", "options", "pros", "cons", "risks", "recommendation", "considerations"),
        expected_schema=DecisionGeneratedOutput,
        min_length=40,
    ),
    EvaluationCase(
        case_id="interview_eval_python_01",
        module="interview",
        prompt_input={
            "technology": "Python",
            "difficulty": "intermediate",
            "question": "Explain Python generators.",
            "candidate_answer": "Generators use yield to produce items lazily one at a time.",
        },
        expected_keywords=("yield",),
        required_fields=("rubric", "overall_score", "verdict", "improvement_suggestions", "model_answer"),
        expected_schema=InterviewEvaluationOutput,
        min_length=40,
    ),
    EvaluationCase(
        case_id="extraction_invoice_01",
        module="extraction",
        prompt_input={
            "text": "Invoice from Acme Corp for $1,250 due 2026-12-30. Contact billing@acme.example.",
        },
        expected_keywords=("acme", "1,250", "billing@acme.example"),
        required_fields=("organizations", "amounts", "emails"),
        expected_schema=ExtractedEntities,
        min_length=30,
    ),
]
