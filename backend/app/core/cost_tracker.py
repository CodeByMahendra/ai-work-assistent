from __future__ import annotations

import math
from dataclasses import dataclass

from app.config import Settings, get_settings


@dataclass(frozen=True, slots=True)
class ModelPricing:
    """Per-model token pricing expressed in USD per 1,000,000 tokens."""

    input_per_1m_usd: float
    output_per_1m_usd: float
    currency: str = "USD"


@dataclass(frozen=True, slots=True)
class CostEstimate:
    """Estimated request cost derived from configurable pricing."""

    configured: bool
    model: str
    input_cost_usd: float | None
    output_cost_usd: float | None
    total_cost_usd: float | None
    currency: str = "USD"
    note: str | None = None


class CostTracker:
    """Calculates estimated LLM costs from a configurable per-model pricing table."""

    def __init__(self, pricing_table: dict[str, dict[str, float]] | None = None) -> None:
        self._pricing: dict[str, ModelPricing] = {}
        if pricing_table:
            self.load_pricing(pricing_table)

    def load_pricing(self, pricing_table: dict[str, dict[str, float]]) -> None:
        parsed: dict[str, ModelPricing] = {}
        for model_name, values in pricing_table.items():
            inp = values.get("input_per_1m_usd")
            out = values.get("output_per_1m_usd")
            if inp is None or out is None:
                continue
            parsed[model_name] = ModelPricing(
                input_per_1m_usd=max(0.0, float(inp)),
                output_per_1m_usd=max(0.0, float(out)),
            )
        self._pricing = parsed

    def get_pricing(self, model: str) -> ModelPricing | None:
        return self._pricing.get(model)

    def configured_models(self) -> list[str]:
        return sorted(self._pricing.keys())

    def estimate_cost(
        self,
        model: str,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> CostEstimate:
        """Compute estimated USD cost if pricing is configured for the given model."""
        pricing = self.get_pricing(model)
        if pricing is None:
            return CostEstimate(
                configured=False,
                model=model,
                input_cost_usd=None,
                output_cost_usd=None,
                total_cost_usd=None,
                note=(
                    f"No pricing configured for model '{model}'. "
                    "Set LLM_PRICING_JSON in environment to enable cost estimation."
                ),
            )

        input_cost = (max(0, prompt_tokens) / 1_000_000) * pricing.input_per_1m_usd
        output_cost = (max(0, completion_tokens) / 1_000_000) * pricing.output_per_1m_usd
        total_cost = input_cost + output_cost
        if not math.isfinite(total_cost):
            total_cost = 0.0

        return CostEstimate(
            configured=True,
            model=model,
            input_cost_usd=round(input_cost, 8),
            output_cost_usd=round(output_cost, 8),
            total_cost_usd=round(total_cost, 8),
            currency=pricing.currency,
            note="Estimated using configured LLM_PRICING_JSON rates.",
        )


_cost_tracker_instance: CostTracker | None = None


def get_cost_tracker(settings: Settings | None = None) -> CostTracker:
    """Return the shared CostTracker configured from settings."""
    global _cost_tracker_instance
    if _cost_tracker_instance is None:
        effective = settings or get_settings()
        _cost_tracker_instance = CostTracker(effective.get_pricing_table())
    return _cost_tracker_instance
