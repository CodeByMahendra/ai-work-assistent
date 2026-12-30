from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import UsageInfo


class ChatRole(str, Enum):
    """Conversation turn roles accepted by the chat module."""

    USER = "user"
    MODEL = "model"


class ChatMessage(BaseModel):
    """A single prior message in the multi-turn conversation history."""

    role: ChatRole = Field(..., description="Message author role ('user' or 'model'; 'assistant' maps to 'model').")
    content: str = Field(..., description="Message text content.")

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, value: object) -> object:
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized == "assistant":
                return ChatRole.MODEL.value
            return normalized
        return value

    @field_validator("content")
    @classmethod
    def validate_content_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Conversation history message content cannot be empty.")
        return stripped


class ChatRequest(BaseModel):
    """Request payload for POST /api/v1/chat and POST /api/v1/chat/stream."""

    message: str = Field(..., description="Current user message to send to the assistant.")
    conversation_history: list[ChatMessage] = Field(
        default_factory=list,
        description="Optional prior turns for multi-turn context.",
    )
    conversation_id: str | None = Field(
        default=None,
        max_length=36,
        description="Optional persistent conversation ID to load/save turns in the database.",
    )
    system_instruction: str | None = Field(
        default=None,
        max_length=2000,
        description="Optional custom system instruction overriding the default assistant persona.",
    )
    model: str | None = Field(
        default=None,
        description="Optional allowlisted Gemini model name.",
    )
    summarize_history: bool = Field(
        default=True,
        description="Summarize older history turns when exceeding configured threshold.",
    )
    use_web_search: bool = Field(
        default=False,
        description=(
            "Enable Gemini built-in Google Search grounding for live info "
            "(weather, news, scores, prices). Subject to API plan/quota."
        ),
    )
    temperature: float | None = Field(
        default=None,
        ge=0.0,
        le=2.0,
        description="Optional sampling temperature override (0.0 to 2.0).",
    )
    top_p: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Optional nucleus sampling top_p override (0.0 to 1.0).",
    )
    max_output_tokens: int | None = Field(
        default=None,
        ge=1,
        le=8192,
        description="Optional maximum output tokens override.",
    )

    @field_validator("message")
    @classmethod
    def validate_message_not_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Message cannot be empty or whitespace.")
        return stripped


class WebSearchSource(BaseModel):
    """Source URL returned by Gemini Google Search grounding."""

    title: str
    url: str


class ChatResponse(BaseModel):
    """Response payload for POST /api/v1/chat."""

    success: bool = Field(default=True)
    response: str = Field(..., description="Generated AI reply.")
    model: str = Field(..., description="Gemini model identifier used to generate the reply.")
    usage: UsageInfo | None = Field(
        default=None,
        description="Token usage statistics when returned by Gemini.",
    )
    usage_is_estimated: bool = Field(
        default=False,
        description="True when token usage was estimated locally instead of provider-reported.",
    )
    conversation_id: str | None = Field(default=None)
    history_summarized: bool = Field(default=False)
    context_note: str | None = Field(default=None)
    web_sources: list[WebSearchSource] = Field(default_factory=list)
    search_queries: list[str] = Field(default_factory=list)
