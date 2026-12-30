from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.logging_config import get_logger
from app.utils.response_formatter import format_error_response

logger = get_logger(__name__)


class AppException(Exception):
    """Base application exception carrying an HTTP status code and error code."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR,
        error_code: str = "APP_ERROR",
        details: Any = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details


class ConfigurationError(AppException):
    """Raised when required server or LLM configuration is missing or invalid."""

    def __init__(self, message: str = "Service configuration is incomplete.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            error_code="CONFIGURATION_ERROR",
        )


class ValidationAppError(AppException):
    """Raised for domain-level input validation errors."""

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            error_code="VALIDATION_ERROR",
            details=details,
        )


class UnauthorizedError(AppException):
    """Raised when required API authorization credentials are missing or invalid."""

    def __init__(self, message: str = "Valid authorization credentials are required.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="UNAUTHORIZED",
        )


class ForbiddenError(AppException):
    """Raised when an authenticated user lacks permission for the requested resource."""

    def __init__(self, message: str = "You do not have permission to perform this action.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="FORBIDDEN",
        )


class NotFoundError(AppException):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str = "Requested resource was not found.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="NOT_FOUND",
        )


class RateLimitExceededError(AppException):
    """Raised when client request rate exceeds the configured limit."""

    def __init__(
        self,
        message: str = "Rate limit exceeded. Please try again shortly.",
        retry_after_seconds: int = 60,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            error_code="RATE_LIMIT_EXCEEDED",
            details={"retry_after_seconds": retry_after_seconds},
        )


class PayloadTooLargeError(AppException):
    """Raised when the HTTP request body exceeds the configured maximum size."""

    def __init__(
        self,
        message: str = "Request body exceeds the maximum allowed size.",
        max_bytes: int | None = None,
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            error_code="PAYLOAD_TOO_LARGE",
            details={"max_bytes": max_bytes} if max_bytes is not None else None,
        )


class LLMServiceError(AppException):
    """Raised when the upstream Gemini API returns an error or empty response."""

    def __init__(
        self,
        message: str = "The AI service encountered an error while processing your request.",
        status_code: int = status.HTTP_502_BAD_GATEWAY,
        error_code: str = "LLM_SERVICE_ERROR",
    ) -> None:
        super().__init__(
            message=message,
            status_code=status_code,
            error_code=error_code,
        )


class LLMTimeoutError(LLMServiceError):
    """Raised when a Gemini API call exceeds the configured timeout."""

    def __init__(
        self,
        message: str = "The AI service timed out. Please try again.",
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            error_code="LLM_TIMEOUT",
        )


class LLMRateLimitError(LLMServiceError):
    """Raised when the Gemini API rate limit or quota is exceeded."""

    def __init__(
        self,
        message: str = "AI service rate limit exceeded. Please retry shortly.",
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            error_code="LLM_RATE_LIMIT",
        )


class LLMResponseParseError(LLMServiceError):
    """Raised when a structured Gemini response cannot be parsed into the target schema."""

    def __init__(
        self,
        message: str = "Failed to parse structured response from the AI service.",
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_502_BAD_GATEWAY,
            error_code="LLM_PARSE_ERROR",
        )


def _format_validation_errors(exc: RequestValidationError) -> list[dict[str, Any]]:
    formatted: list[dict[str, Any]] = []
    for err in exc.errors():
        loc_parts = [str(part) for part in err.get("loc", []) if part != "body"]
        formatted.append(
            {
                "field": ".".join(loc_parts) if loc_parts else "request",
                "message": err.get("msg", "Invalid value."),
                "type": err.get("type", "value_error"),
            }
        )
    return formatted


def register_exception_handlers(app: FastAPI) -> None:
    """Register centralized exception handlers on the FastAPI application."""

    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException):
        logger.warning(
            "Handled AppException on %s %s: code=%s status=%d message=%s",
            request.method,
            request.url.path,
            exc.error_code,
            exc.status_code,
            exc.message,
        )
        return format_error_response(
            code=exc.error_code,
            message=exc.message,
            status_code=exc.status_code,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        details = _format_validation_errors(exc)
        logger.info(
            "Request validation failed on %s %s: %d error(s)",
            request.method,
            request.url.path,
            len(details),
        )
        return format_error_response(
            code="VALIDATION_ERROR",
            message="Request validation failed.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            details=details,
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        logger.info(
            "HTTP exception on %s %s: status=%d detail=%s",
            request.method,
            request.url.path,
            exc.status_code,
            exc.detail,
        )
        return format_error_response(
            code=f"HTTP_{exc.status_code}",
            message=str(exc.detail),
            status_code=exc.status_code,
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception(
            "Unhandled exception on %s %s: %s",
            request.method,
            request.url.path,
            type(exc).__name__,
        )
        return format_error_response(
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected server error occurred.",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
