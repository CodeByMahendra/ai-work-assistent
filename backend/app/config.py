from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
ENV_FILE_PATH = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    """Application settings loaded from environment variables and optional .env file."""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE_PATH,
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = Field(default="AI Work Assistant")
    app_version: str = Field(default="2.0.0")
    app_env: str = Field(default="development")
    debug: bool = Field(default=False)
    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000, ge=1, le=65535)
    log_level: str = Field(default="INFO")

    # CORS (accepts comma-separated string or JSON list string)
    cors_origins: str = Field(default="http://localhost:3000,http://localhost:5173")

    # Security & Guardrails
    api_auth_token: SecretStr = Field(default=SecretStr(""))
    rate_limit_enabled: bool = Field(default=True)
    rate_limit_requests_per_minute: int = Field(default=60, ge=1, le=10000)
    max_request_body_bytes: int = Field(default=262144, ge=1024)

    # Gemini LLM configuration
    gemini_api_key: SecretStr = Field(default=SecretStr(""))
    gemini_model: str = Field(default="gemini-3.5-flash-lite")
    gemini_allowed_models: str = Field(
        default="gemini-3.5-flash-lite,gemini-3.5-flash,gemini-3.6-flash,gemini-2.5-flash"
    )
    gemini_timeout_seconds: float = Field(default=60.0, gt=0.0, le=300.0)
    gemini_max_retries: int = Field(default=2, ge=0, le=5)
    gemini_retry_base_delay_seconds: float = Field(default=0.5, gt=0.0, le=10.0)
    gemini_retry_max_delay_seconds: float = Field(default=8.0, gt=0.0, le=60.0)
    gemini_default_temperature: float = Field(default=0.7, ge=0.0, le=2.0)
    gemini_default_top_p: float = Field(default=0.95, ge=0.0, le=1.0)
    gemini_default_max_output_tokens: int = Field(default=2048, ge=1, le=65536)

    # Configurable pricing table JSON (never hardcodes outdated pricing).
    # Example: {"gemini-2.5-flash":{"input_per_1m_usd":0.30,"output_per_1m_usd":2.50}}
    llm_pricing_json: str = Field(default="")

    # Validation & Context Window Limits
    chat_max_message_length: int = Field(default=4000, ge=1)
    chat_max_history_messages: int = Field(default=20, ge=0)
    chat_max_history_item_length: int = Field(default=4000, ge=1)
    chat_summarize_threshold_messages: int = Field(default=12, ge=2)
    chat_keep_recent_messages: int = Field(default=4, ge=1)
    email_max_input_length: int = Field(default=5000, ge=1)
    translation_max_input_length: int = Field(default=5000, ge=1)
    document_max_chars: int = Field(default=40000, ge=100)
    document_max_estimated_tokens: int = Field(default=10000, ge=50)
    decision_max_options: int = Field(default=8, ge=2)
    decision_max_input_length: int = Field(default=6000, ge=100)
    interview_max_answer_length: int = Field(default=6000, ge=100)
    extraction_max_input_length: int = Field(default=12000, ge=50)

    # RAG / Knowledge Base configuration (LangChain + Gemini Embeddings + Qdrant)
    gemini_embedding_model: str = Field(default="gemini-embedding-001")
    qdrant_url: str | None = Field(default=None)
    qdrant_api_key: SecretStr = Field(default=SecretStr(""))
    qdrant_path: str = Field(default="./qdrant_data")
    qdrant_collection_name: str = Field(default="ai_work_assistant_docs")
    rag_chunk_size: int = Field(default=1000, ge=100, le=8000)
    rag_chunk_overlap: int = Field(default=200, ge=0, le=2000)
    rag_top_k_default: int = Field(default=4, ge=1, le=20)
    rag_max_file_size_mb: int = Field(default=10, ge=1, le=50)

    # Database configuration (PostgreSQL recommended in production; SQLite supported for local/tests)
    database_url: str = Field(default="sqlite:///./ai_work_assistant.db")

    def get_cors_origins(self) -> list[str]:
        """Parse CORS origins from a comma-separated string or JSON array string."""
        raw = self.cors_origins.strip()
        if not raw:
            return []
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(item).strip() for item in parsed if str(item).strip()]
            except json.JSONDecodeError:
                pass
        return [origin.strip() for origin in raw.split(",") if origin.strip()]

    def get_allowed_models(self) -> list[str]:
        """Return deduplicated allowlisted Gemini model names."""
        raw = self.gemini_allowed_models.strip()
        models: list[str] = []
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    models = [str(m).strip() for m in parsed if str(m).strip()]
            except json.JSONDecodeError:
                models = []
        if not models and raw:
            models = [m.strip() for m in raw.split(",") if m.strip()]
        if self.gemini_model and self.gemini_model not in models:
            models.insert(0, self.gemini_model)
        return list(dict.fromkeys(models))

    def get_pricing_table(self) -> dict[str, dict[str, float]]:
        """Parse configurable per-model token pricing JSON (USD per 1M tokens)."""
        raw = self.llm_pricing_json.strip()
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            return {}
        if not isinstance(data, dict):
            return {}
        parsed: dict[str, dict[str, float]] = {}
        for model_name, values in data.items():
            if not isinstance(values, dict):
                continue
            inp = values.get("input_per_1m_usd")
            out = values.get("output_per_1m_usd")
            if isinstance(inp, (int, float)) and isinstance(out, (int, float)):
                parsed[str(model_name)] = {
                    "input_per_1m_usd": float(inp),
                    "output_per_1m_usd": float(out),
                }
        return parsed

    @property
    def has_gemini_api_key(self) -> bool:
        """Return True when a non-empty, non-placeholder Gemini API key is configured."""
        value = self.gemini_api_key.get_secret_value().strip()
        return bool(value) and value != "your_gemini_api_key_here"

    @property
    def has_api_auth_token(self) -> bool:
        """Return True when backend bearer/API-key auth is enabled for modifying resources."""
        return bool(self.api_auth_token.get_secret_value().strip())


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
