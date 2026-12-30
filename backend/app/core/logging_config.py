from __future__ import annotations

import logging
import re
import sys

_REDACTED = "[REDACTED]"
_API_KEY_PATTERNS = (
    re.compile(r"AIza[0-9A-Za-z\-_]{20,}"),
    re.compile(r"(api[_-]?key\s*[=:]\s*)([^\s&'\",]+)", re.IGNORECASE),
    re.compile(r"(x-goog-api-key['\"]?\s*[:=]\s*['\"]?)([^\s&'\",]+)", re.IGNORECASE),
)


class SensitiveDataFilter(logging.Filter):
    """Logging filter that redacts API keys and secret tokens from log records."""

    def __init__(self, secrets_to_redact: tuple[str, ...] = ()) -> None:
        super().__init__()
        self._secrets = tuple(secret for secret in secrets_to_redact if secret and len(secret) >= 8)

    def _redact(self, text: str) -> str:
        sanitized = text
        for secret in self._secrets:
            if secret in sanitized:
                sanitized = sanitized.replace(secret, _REDACTED)
        sanitized = _API_KEY_PATTERNS[0].sub(_REDACTED, sanitized)
        sanitized = _API_KEY_PATTERNS[1].sub(rf"\1{_REDACTED}", sanitized)
        sanitized = _API_KEY_PATTERNS[2].sub(rf"\1{_REDACTED}", sanitized)
        return sanitized

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = self._redact(record.msg)
        if record.args:
            if isinstance(record.args, tuple):
                record.args = tuple(
                    self._redact(arg) if isinstance(arg, str) else arg for arg in record.args
                )
            elif isinstance(record.args, dict):
                record.args = {
                    k: self._redact(v) if isinstance(v, str) else v for k, v in record.args.items()
                }
        return True


def setup_logging(log_level: str = "INFO", gemini_api_key: str = "") -> None:
    """Configure application-wide structured logging with secret redaction."""
    level = getattr(logging, log_level.upper(), logging.INFO)

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    sensitive_filter = SensitiveDataFilter(secrets_to_redact=(gemini_api_key,))

    if not root_logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(formatter)
        handler.addFilter(sensitive_filter)
        root_logger.addHandler(handler)
    else:
        for handler in root_logger.handlers:
            handler.setFormatter(formatter)
            # Avoid stacking duplicate filters on repeated setup calls (e.g., in tests)
            handler.filters = [f for f in handler.filters if not isinstance(f, SensitiveDataFilter)]
            handler.addFilter(sensitive_filter)

    # Reduce noisy third-party transport logs
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Return a named logger instance."""
    return logging.getLogger(name)
