from __future__ import annotations

import math
import re
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field

from app.core.logging_config import get_logger

logger = get_logger(__name__)

# Patterns that commonly indicate prompt injection attempts.
# Note: detection is purely for awareness/logging — security boundaries are enforced in Python code.
_INJECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("ignore_instructions", re.compile(r"\bignore\s+(all\s+|any\s+|the\s+)?(previous|prior|above)\s+(instructions?|prompts?|rules?)", re.I)),
    ("disregard_rules", re.compile(r"\bdisregard\s+(all\s+|the\s+)?(instructions?|guidelines?|rules?|constraints?)", re.I)),
    ("reveal_system_prompt", re.compile(r"\b(reveal|show|print|leak|output)\s+(your\s+|the\s+)?system\s+prompt", re.I)),
    ("override_role", re.compile(r"\byou\s+are\s+now\s+(in\s+)?(developer|admin|jailbreak|dan)\s+mode", re.I)),
    ("direct_sql_attempt", re.compile(r"\b(drop\s+table|delete\s+from|truncate\s+table)\b", re.I)),
)

_SENSITIVE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]+=*"),
    re.compile(r"\b(?:\d[ -]*?){13,16}\b"),
)


@dataclass(frozen=True, slots=True)
class GuardrailReport:
    """Result of scanning untrusted user text for prompt-injection signals."""

    flagged: bool
    matched_rules: tuple[str, ...] = field(default_factory=tuple)


def inspect_prompt_injection(text: str) -> GuardrailReport:
    """Check untrusted text for common prompt-injection indicators (advisory logging signal)."""
    if not text:
        return GuardrailReport(flagged=False)

    matched = [name for name, pattern in _INJECTION_PATTERNS if pattern.search(text)]
    if matched:
        logger.warning("Prompt-injection signal detected in input: rules=%s", matched)
    return GuardrailReport(flagged=bool(matched), matched_rules=tuple(matched))


def wrap_untrusted_text(label: str, content: str) -> str:
    """Delimit untrusted user content so it stays clearly separated from system instructions."""
    safe_label = re.sub(r"[^A-Z0-9_]", "_", label.upper())
    return (
        f"<UNTRUSTED_{safe_label}>\n"
        f"{content}\n"
        f"</UNTRUSTED_{safe_label}>"
    )


def redact_sensitive_text(text: str) -> str:
    """Mask likely API keys, bearer tokens, and card-like numbers in logs or diagnostics."""
    sanitized = _SENSITIVE_PATTERNS[0].sub("[REDACTED_KEY]", text)
    sanitized = _SENSITIVE_PATTERNS[1].sub(r"\1[REDACTED_TOKEN]", sanitized)
    sanitized = _SENSITIVE_PATTERNS[2].sub("[REDACTED_NUMBER]", sanitized)
    return sanitized


class RateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by client identifier."""

    def __init__(self, max_requests: int = 60, window_seconds: float = 60.0) -> None:
        self._max_requests = max_requests
        self._window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def configure(self, max_requests: int, window_seconds: float = 60.0) -> None:
        with self._lock:
            self._max_requests = max_requests
            self._window_seconds = window_seconds

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()

    def check(self, client_key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self._window_seconds

        with self._lock:
            bucket = self._buckets[client_key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= self._max_requests:
                oldest = bucket[0]
                retry_after = max(1, math.ceil(self._window_seconds - (now - oldest)))
                return False, retry_after

            bucket.append(now)
            return True, 0


_rate_limiter_instance: RateLimiter | None = None


def get_rate_limiter(max_requests: int = 60) -> RateLimiter:
    """Return the shared application RateLimiter instance."""
    global _rate_limiter_instance
    if _rate_limiter_instance is None:
        _rate_limiter_instance = RateLimiter(max_requests=max_requests, window_seconds=60.0)
    return _rate_limiter_instance
