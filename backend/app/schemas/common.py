from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class UsageInfo(BaseModel):
    """Token usage statistics returned by Gemini when available."""

    prompt_tokens: int | None = Field(default=None, description="Number of input tokens used.")
    completion_tokens: int | None = Field(default=None, description="Number of generated output tokens.")
    total_tokens: int | None = Field(default=None, description="Total tokens consumed for the request.")


class ErrorDetail(BaseModel):
    """Structured error payload for consistent API error responses."""

    code: str = Field(..., description="Machine-readable error code.")
    message: str = Field(..., description="Human-readable error description.")
    details: Any = Field(default=None, description="Optional additional validation or error context.")


class ErrorResponse(BaseModel):
    """Standard error response envelope returned by all endpoints."""

    success: bool = Field(default=False)
    error: ErrorDetail


class HealthResponse(BaseModel):
    """Health check response schema."""

    status: str = Field(..., description="Current service health status.")
    app_name: str
    version: str
    environment: str
    gemini_configured: bool = Field(..., description="Whether a Gemini API key is configured.")
    gemini_model: str
    timestamp: datetime
