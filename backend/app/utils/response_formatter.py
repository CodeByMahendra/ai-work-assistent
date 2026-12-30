from __future__ import annotations

from typing import Any

from fastapi.responses import JSONResponse

from app.schemas.common import ErrorDetail, ErrorResponse, UsageInfo


def format_error_response(
    code: str,
    message: str,
    status_code: int,
    details: Any = None,
) -> JSONResponse:
    """Build a consistent JSON error response matching ErrorResponse."""
    payload = ErrorResponse(
        success=False,
        error=ErrorDetail(code=code, message=message, details=details),
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump())


def extract_usage_info(usage_metadata: Any) -> UsageInfo | None:
    """Extract normalized token usage counts from a Gemini SDK usage_metadata object."""
    if usage_metadata is None:
        return None

    prompt_tokens = getattr(usage_metadata, "prompt_token_count", None)
    completion_tokens = getattr(usage_metadata, "candidates_token_count", None)
    total_tokens = getattr(usage_metadata, "total_token_count", None)

    if prompt_tokens is None and completion_tokens is None and total_tokens is None:
        return None

    return UsageInfo(
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
    )
