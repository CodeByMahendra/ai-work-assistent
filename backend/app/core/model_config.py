from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings
from app.core.exceptions import ValidationAppError

# Module-level generation defaults tuned for each task while remaining overridable.
_MODULE_TEMPERATURE_DEFAULTS: dict[str, float] = {
    "chat": 0.7,
    "email": 0.5,
    "translation": 0.2,
    "document": 0.3,
    "decision": 0.4,
    "tasks": 0.2,
    "interview": 0.5,
    "extraction": 0.0,
    "summarization": 0.2,
}

_MODULE_TOP_P_DEFAULTS: dict[str, float] = {
    "chat": 0.95,
    "email": 0.9,
    "translation": 0.9,
    "document": 0.9,
    "decision": 0.9,
    "tasks": 0.85,
    "interview": 0.9,
    "extraction": 0.8,
    "summarization": 0.85,
}


@dataclass(frozen=True, slots=True)
class ModelGenerationConfig:
    """Centralized configuration passed to Gemini generation calls."""

    model: str
    temperature: float
    top_p: float
    max_output_tokens: int
    timeout_seconds: float


def validate_model_allowed(model_name: str | None, settings: Settings) -> str:
    """Return the validated model name, rejecting models outside the configured allowlist."""
    if not model_name or not model_name.strip():
        return settings.gemini_model

    candidate = model_name.strip()
    allowed = settings.get_allowed_models()
    if candidate not in allowed:
        raise ValidationAppError(
            message=f"Model '{candidate}' is not permitted.",
            details={"field": "model", "allowed_models": allowed},
        )
    return candidate


def get_default_model_config(settings: Settings) -> ModelGenerationConfig:
    """Build the default generation configuration from application settings."""
    return ModelGenerationConfig(
        model=settings.gemini_model,
        temperature=settings.gemini_default_temperature,
        top_p=settings.gemini_default_top_p,
        max_output_tokens=settings.gemini_default_max_output_tokens,
        timeout_seconds=settings.gemini_timeout_seconds,
    )


def get_module_model_config(
    settings: Settings,
    module_name: str,
    *,
    model: str | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    max_output_tokens: int | None = None,
    timeout_seconds: float | None = None,
) -> ModelGenerationConfig:
    """Build a module-tuned model configuration with validated request-level overrides."""
    resolved_model = validate_model_allowed(model, settings)

    default_temp = (
        settings.gemini_default_temperature
        if module_name == "chat"
        else _MODULE_TEMPERATURE_DEFAULTS.get(module_name, settings.gemini_default_temperature)
    )
    default_top_p = (
        settings.gemini_default_top_p
        if module_name == "chat"
        else _MODULE_TOP_P_DEFAULTS.get(module_name, settings.gemini_default_top_p)
    )

    resolved_temp = default_temp if temperature is None else temperature
    resolved_top_p = default_top_p if top_p is None else top_p
    resolved_max_tokens = (
        settings.gemini_default_max_output_tokens
        if max_output_tokens is None
        else max_output_tokens
    )
    resolved_timeout = (
        settings.gemini_timeout_seconds if timeout_seconds is None else timeout_seconds
    )

    if not (0.0 <= resolved_temp <= 2.0):
        raise ValidationAppError("temperature must be between 0.0 and 2.0.")
    if not (0.0 <= resolved_top_p <= 1.0):
        raise ValidationAppError("top_p must be between 0.0 and 1.0.")
    if resolved_max_tokens < 1 or resolved_max_tokens > 65536:
        raise ValidationAppError("max_output_tokens must be between 1 and 65536.")

    return ModelGenerationConfig(
        model=resolved_model,
        temperature=resolved_temp,
        top_p=resolved_top_p,
        max_output_tokens=resolved_max_tokens,
        timeout_seconds=resolved_timeout,
    )
