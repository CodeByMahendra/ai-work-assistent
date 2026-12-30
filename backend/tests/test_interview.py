from __future__ import annotations

from unittest.mock import MagicMock

from fastapi.testclient import TestClient

from app.core.llm_client import StructuredLLMResponse
from app.modules.interview.schemas import (
    InterviewEvaluationOutput,
    InterviewQuestionItem,
    InterviewQuestionsOutput,
    RubricBreakdown,
)


def test_interview_generate_and_evaluate(app_client: TestClient, mock_llm_client: MagicMock) -> None:
    q_out = InterviewQuestionsOutput(
        questions=[
            InterviewQuestionItem(
                question="How does FastAPI validate request bodies?",
                difficulty="intermediate",
                expected_focus_points=["Pydantic v2", "type hints", "422 responses"],
                hint="Think about data validation libraries.",
            )
        ]
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=q_out,
        raw_text=q_out.model_dump_json(),
        model="gemini-2.5-flash",
    )

    gen_resp = app_client.post(
        "/api/v1/interview/generate",
        json={"technology": "FastAPI", "difficulty": "intermediate", "num_questions": 1},
    )
    assert gen_resp.status_code == 200
    assert gen_resp.json()["questions"][0]["question"].startswith("How does FastAPI")

    eval_out = InterviewEvaluationOutput(
        rubric=RubricBreakdown(
            technical_accuracy=25,
            completeness=20,
            clarity_and_structure=18,
            practical_depth=20,
        ),
        overall_score=10,  # Intentionally mismatched; backend must recompute authoritative sum (83)
        verdict="Strong answer",
        strengths=["Mentioned Pydantic"],
        weaknesses=["Missing mention of dependency validation"],
        improvement_suggestions=["Add a concrete example with Field validators."],
        model_answer="FastAPI uses Pydantic v2 models derived from Python type annotations.",
    )
    mock_llm_client.generate_structured_response.return_value = StructuredLLMResponse(
        parsed=eval_out,
        raw_text=eval_out.model_dump_json(),
        model="gemini-2.5-flash",
    )

    eval_resp = app_client.post(
        "/api/v1/interview/evaluate",
        json={
            "technology": "FastAPI",
            "difficulty": "intermediate",
            "question": "How does FastAPI validate request bodies?",
            "candidate_answer": "It uses Pydantic models and returns 422 on invalid input.",
        },
    )
    assert eval_resp.status_code == 200
    data = eval_resp.json()
    assert data["overall_score"] == 83
    assert data["rubric"]["technical_accuracy"] == 25


def test_interview_rejects_unsupported_technology(app_client: TestClient) -> None:
    resp = app_client.post(
        "/api/v1/interview/generate",
        json={"technology": "COBOL", "difficulty": "senior"},
    )
    assert resp.status_code == 422
