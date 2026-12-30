from __future__ import annotations

import time
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from evaluation.metrics import CaseScore, score_output, summarize_latencies
from evaluation.test_cases import DEFAULT_TEST_CASES, EvaluationCase

EvalRunner = Callable[[EvaluationCase, str], Awaitable[Any]]


@dataclass(frozen=True, slots=True)
class CaseResult:
    case_id: str
    module: str
    model: str
    latency_ms: float
    score: CaseScore
    error: str | None = None


@dataclass(frozen=True, slots=True)
class ModelEvaluationReport:
    model: str
    total_cases: int
    passed_cases: int
    pass_rate: float
    avg_overall_score: float
    avg_relevance_score: float
    avg_completeness_score: float
    latency_stats_ms: dict[str, float]
    results: list[CaseResult] = field(default_factory=list)


class LLMEvaluator:
    """Runs deterministic evaluation suites and supports cross-model comparison."""

    def __init__(self, cases: Sequence[EvaluationCase] | None = None) -> None:
        self._cases = list(cases) if cases is not None else list(DEFAULT_TEST_CASES)

    async def evaluate_model(
        self,
        model: str,
        runner: EvalRunner,
        *,
        pass_threshold: float = 0.7,
    ) -> ModelEvaluationReport:
        results: list[CaseResult] = []
        latencies: list[float] = []

        for case in self._cases:
            start = time.perf_counter()
            error_msg: str | None = None
            output: Any = None
            try:
                output = await runner(case, model)
            except Exception as exc:
                error_msg = f"{type(exc).__name__}: {exc}"
            elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
            latencies.append(elapsed_ms)

            score = (
                CaseScore(
                    non_empty=False,
                    schema_valid=False,
                    relevance_score=0.0,
                    completeness_score=0.0,
                    overall_score=0.0,
                    passed=False,
                    notes=(error_msg,),
                )
                if error_msg is not None
                else score_output(
                    output,
                    schema=case.expected_schema,
                    expected_keywords=case.expected_keywords,
                    required_fields=case.required_fields,
                    min_length=case.min_length,
                    pass_threshold=pass_threshold,
                )
            )
            results.append(
                CaseResult(
                    case_id=case.case_id,
                    module=case.module,
                    model=model,
                    latency_ms=elapsed_ms,
                    score=score,
                    error=error_msg,
                )
            )

        total = len(results)
        passed = sum(1 for r in results if r.score.passed)
        return ModelEvaluationReport(
            model=model,
            total_cases=total,
            passed_cases=passed,
            pass_rate=round(passed / total, 4) if total else 0.0,
            avg_overall_score=round(sum(r.score.overall_score for r in results) / total, 4) if total else 0.0,
            avg_relevance_score=round(sum(r.score.relevance_score for r in results) / total, 4) if total else 0.0,
            avg_completeness_score=round(sum(r.score.completeness_score for r in results) / total, 4) if total else 0.0,
            latency_stats_ms=summarize_latencies(latencies),
            results=results,
        )

    async def compare_models(
        self,
        models: Sequence[str],
        runner: EvalRunner,
        *,
        pass_threshold: float = 0.7,
    ) -> dict[str, Any]:
        """Evaluate multiple models on identical cases and rank them by quality and latency."""
        reports = [
            await self.evaluate_model(model, runner, pass_threshold=pass_threshold)
            for model in models
        ]
        ranked = sorted(
            reports,
            key=lambda r: (r.avg_overall_score, r.pass_rate, -r.latency_stats_ms["avg_ms"]),
            reverse=True,
        )
        return {
            "models_evaluated": list(models),
            "winner": ranked[0].model if ranked else None,
            "comparison": [
                {
                    "model": r.model,
                    "pass_rate": r.pass_rate,
                    "avg_overall_score": r.avg_overall_score,
                    "avg_relevance_score": r.avg_relevance_score,
                    "avg_completeness_score": r.avg_completeness_score,
                    "avg_latency_ms": r.latency_stats_ms["avg_ms"],
                }
                for r in ranked
            ],
            "reports": reports,
        }
