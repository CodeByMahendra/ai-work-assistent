from __future__ import annotations

import math
import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app.core.cost_tracker import CostEstimate
from app.schemas.common import UsageInfo


def estimate_tokens(text: str) -> int:
    """Estimate token count heuristically (~4 characters per token, minimum 1 for non-empty text).

    Clearly an approximation — always prefer provider-reported usage_metadata when available.
    """
    stripped = text.strip()
    if not stripped:
        return 0
    by_chars = math.ceil(len(stripped) / 4)
    by_words = math.ceil(len(stripped.split()) * 1.3)
    return max(1, min(max(by_chars, by_words), len(stripped)))


@dataclass(frozen=True, slots=True)
class ResolvedTokenUsage:
    """Token counts with explicit provenance (actual provider usage vs heuristic estimate)."""

    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    is_estimated: bool

    def to_usage_info(self) -> UsageInfo:
        return UsageInfo(
            prompt_tokens=self.prompt_tokens,
            completion_tokens=self.completion_tokens,
            total_tokens=self.total_tokens,
        )


def resolve_token_usage(
    provider_usage: UsageInfo | None,
    *,
    prompt_text: str = "",
    output_text: str = "",
) -> ResolvedTokenUsage:
    """Prefer provider-reported token counts; fall back to clearly labeled estimates."""
    if provider_usage is not None and (
        provider_usage.prompt_tokens is not None or provider_usage.completion_tokens is not None
    ):
        prompt_t = provider_usage.prompt_tokens or 0
        completion_t = provider_usage.completion_tokens or 0
        total_t = provider_usage.total_tokens if provider_usage.total_tokens is not None else (prompt_t + completion_t)
        return ResolvedTokenUsage(
            prompt_tokens=prompt_t,
            completion_tokens=completion_t,
            total_tokens=total_t,
            is_estimated=False,
        )

    est_prompt = estimate_tokens(prompt_text)
    est_completion = estimate_tokens(output_text)
    return ResolvedTokenUsage(
        prompt_tokens=est_prompt,
        completion_tokens=est_completion,
        total_tokens=est_prompt + est_completion,
        is_estimated=True,
    )


@dataclass(slots=True)
class _BucketStats:
    requests: int = 0
    prompt_tokens_actual: int = 0
    completion_tokens_actual: int = 0
    prompt_tokens_estimated: int = 0
    completion_tokens_estimated: int = 0
    total_estimated_cost_usd: float = 0.0
    priced_requests: int = 0
    total_latency_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "requests": self.requests,
            "prompt_tokens_actual": self.prompt_tokens_actual,
            "completion_tokens_actual": self.completion_tokens_actual,
            "prompt_tokens_estimated": self.prompt_tokens_estimated,
            "completion_tokens_estimated": self.completion_tokens_estimated,
            "total_tokens": (
                self.prompt_tokens_actual
                + self.completion_tokens_actual
                + self.prompt_tokens_estimated
                + self.completion_tokens_estimated
            ),
            "estimated_cost_usd": round(self.total_estimated_cost_usd, 8)
            if self.priced_requests > 0
            else None,
            "priced_requests": self.priced_requests,
            "avg_latency_ms": round(self.total_latency_ms / self.requests, 2)
            if self.requests > 0
            else 0.0,
        }


class TokenUsageTracker:
    """Thread-safe in-memory tracker distinguishing actual provider vs estimated token usage."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started_at = datetime.now(timezone.utc)
        self._overall = _BucketStats()
        self._by_model: dict[str, _BucketStats] = {}
        self._by_module: dict[str, _BucketStats] = {}

    def record(
        self,
        *,
        module: str,
        model: str,
        usage: ResolvedTokenUsage,
        latency_ms: float = 0.0,
        cost: CostEstimate | None = None,
    ) -> None:
        with self._lock:
            for bucket in (
                self._overall,
                self._by_model.setdefault(model, _BucketStats()),
                self._by_module.setdefault(module, _BucketStats()),
            ):
                bucket.requests += 1
                bucket.total_latency_ms += max(0.0, latency_ms)
                if usage.is_estimated:
                    bucket.prompt_tokens_estimated += usage.prompt_tokens
                    bucket.completion_tokens_estimated += usage.completion_tokens
                else:
                    bucket.prompt_tokens_actual += usage.prompt_tokens
                    bucket.completion_tokens_actual += usage.completion_tokens
                if cost is not None and cost.configured and cost.total_cost_usd is not None:
                    bucket.total_estimated_cost_usd += cost.total_cost_usd
                    bucket.priced_requests += 1

    def get_summary(self) -> dict[str, Any]:
        with self._lock:
            return {
                "tracking_scope": "in_memory_since_startup",
                "started_at": self._started_at.isoformat(),
                "overall": self._overall.to_dict(),
                "by_model": {k: v.to_dict() for k, v in sorted(self._by_model.items())},
                "by_module": {k: v.to_dict() for k, v in sorted(self._by_module.items())},
            }

    def reset(self) -> None:
        with self._lock:
            self._started_at = datetime.now(timezone.utc)
            self._overall = _BucketStats()
            self._by_model.clear()
            self._by_module.clear()


_token_tracker_instance: TokenUsageTracker | None = None


def get_token_tracker() -> TokenUsageTracker:
    """Return the shared TokenUsageTracker singleton."""
    global _token_tracker_instance
    if _token_tracker_instance is None:
        _token_tracker_instance = TokenUsageTracker()
    return _token_tracker_instance
