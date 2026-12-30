from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError


@dataclass(frozen=True, slots=True)
class CaseScore:
    """Computed deterministic quality metrics for one evaluation output."""

    non_empty: bool
    schema_valid: bool
    relevance_score: float       # 0.0 to 1.0
    completeness_score: float    # 0.0 to 1.0
    overall_score: float         # 0.0 to 1.0
    passed: bool
    notes: tuple[str, ...] = ()


def check_non_empty(output: Any) -> bool:
    if output is None:
        return False
    if isinstance(output, str):
        return bool(output.strip())
    if isinstance(output, BaseModel):
        return bool(output.model_dump())
    if isinstance(output, (dict, list)):
        return len(output) > 0
    return bool(str(output).strip())


def check_structured_schema(output: Any, schema: type[BaseModel] | None) -> bool:
    """Validate structured output against an expected Pydantic model when provided."""
    if schema is None:
        return True
    if isinstance(output, schema):
        return True
    try:
        if isinstance(output, str):
            schema.model_validate_json(output)
            return True
        if isinstance(output, dict):
            schema.model_validate(output)
            return True
        if isinstance(output, BaseModel):
            schema.model_validate(output.model_dump())
            return True
    except ValidationError:
        return False
    return False


def _output_to_text(output: Any) -> str:
    if output is None:
        return ""
    if isinstance(output, str):
        return output
    if isinstance(output, BaseModel):
        return output.model_dump_json()
    if isinstance(output, (dict, list)):
        return json.dumps(output, ensure_ascii=False)
    return str(output)


def check_relevance(output: Any, expected_keywords: tuple[str, ...]) -> float:
    """Compute fraction of expected relevance keywords present in the output."""
    if not expected_keywords:
        return 1.0 if check_non_empty(output) else 0.0
    text = _output_to_text(output).lower()
    hits = sum(1 for kw in expected_keywords if kw.lower() in text)
    return round(hits / len(expected_keywords), 4)


def check_completeness(
    output: Any,
    required_fields: tuple[str, ...] = (),
    min_length: int = 1,
) -> float:
    """Score completeness based on required structured fields and minimum output length."""
    text = _output_to_text(output)
    checks: list[float] = [1.0 if len(text.strip()) >= min_length else 0.0]

    if required_fields:
        data: dict[str, Any] = {}
        if isinstance(output, BaseModel):
            data = output.model_dump()
        elif isinstance(output, dict):
            data = output
        elif isinstance(output, str):
            try:
                parsed = json.loads(output)
                if isinstance(parsed, dict):
                    data = parsed
            except json.JSONDecodeError:
                data = {}

        present = 0
        for field_name in required_fields:
            val = data.get(field_name)
            if val is not None and val != "" and val != [] and val != {}:
                present += 1
        checks.append(present / len(required_fields))

    return round(sum(checks) / len(checks), 4)


def score_output(
    output: Any,
    *,
    schema: type[BaseModel] | None = None,
    expected_keywords: tuple[str, ...] = (),
    required_fields: tuple[str, ...] = (),
    min_length: int = 1,
    pass_threshold: float = 0.7,
) -> CaseScore:
    non_empty = check_non_empty(output)
    schema_valid = check_structured_schema(output, schema)
    relevance = check_relevance(output, expected_keywords)
    completeness = check_completeness(output, required_fields=required_fields, min_length=min_length)

    notes: list[str] = []
    if not non_empty:
        notes.append("Output is empty.")
    if not schema_valid:
        notes.append(f"Output failed schema validation ({schema.__name__ if schema else 'none'}).")
    if relevance < 1.0 and expected_keywords:
        notes.append(f"Relevance keyword coverage: {relevance:.0%}.")
    if completeness < 1.0:
        notes.append(f"Completeness score: {completeness:.0%}.")

    overall = round(
        (0.25 if non_empty else 0.0)
        + (0.25 if schema_valid else 0.0)
        + (0.25 * relevance)
        + (0.25 * completeness),
        4,
    )
    passed = non_empty and schema_valid and overall >= pass_threshold

    return CaseScore(
        non_empty=non_empty,
        schema_valid=schema_valid,
        relevance_score=relevance,
        completeness_score=completeness,
        overall_score=overall,
        passed=passed,
        notes=tuple(notes),
    )


def summarize_latencies(latencies_ms: list[float]) -> dict[str, float]:
    """Compute min, avg, p95, and max latency statistics in milliseconds."""
    if not latencies_ms:
        return {"min_ms": 0.0, "avg_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0}
    ordered = sorted(latencies_ms)
    p95_idx = min(len(ordered) - 1, max(0, math.ceil(0.95 * len(ordered)) - 1))
    return {
        "min_ms": round(ordered[0], 2),
        "avg_ms": round(sum(ordered) / len(ordered), 2),
        "p95_ms": round(ordered[p95_idx], 2),
        "max_ms": round(ordered[-1], 2),
    }
