from __future__ import annotations

import json
from collections.abc import AsyncIterator

from sqlalchemy.orm import Session

from app.config import Settings
from app.core.context_manager import ConversationContextManager, PreparedContext
from app.core.exceptions import AppException, ForbiddenError, ValidationAppError
from app.core.guardrails import inspect_prompt_injection
from app.core.llm_client import GeminiClient, LLMMessage
from app.core.logging_config import get_logger
from app.core.model_config import get_module_model_config
from app.core.prompt_manager import PromptManager
from app.db.models import ConversationModel, MessageModel
from app.modules.chat.schemas import ChatRequest, ChatResponse, WebSearchSource

logger = get_logger(__name__)


def _sse_event(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


class ChatService:
    """Business logic for multi-turn, streaming, and optionally persisted Smart AI Chat."""

    def __init__(
        self,
        llm_client: GeminiClient,
        prompt_manager: PromptManager,
        settings: Settings,
        db: Session | None = None,
        owner_id: str = "default",
    ) -> None:
        self._llm_client = llm_client
        self._prompt_manager = prompt_manager
        self._settings = settings
        self._db = db
        self._owner_id = owner_id
        self._context_manager = ConversationContextManager(settings)

    def _validate_limits(self, request: ChatRequest) -> None:
        if len(request.message) > self._settings.chat_max_message_length:
            raise ValidationAppError(
                message=(
                    f"Message exceeds maximum allowed length of "
                    f"{self._settings.chat_max_message_length} characters."
                ),
                details={"field": "message", "max_length": self._settings.chat_max_message_length},
            )

        if len(request.conversation_history) > self._settings.chat_max_history_messages:
            raise ValidationAppError(
                message=(
                    f"Conversation history exceeds maximum allowed limit of "
                    f"{self._settings.chat_max_history_messages} messages."
                ),
                details={
                    "field": "conversation_history",
                    "max_messages": self._settings.chat_max_history_messages,
                },
            )

        for idx, item in enumerate(request.conversation_history):
            if len(item.content) > self._settings.chat_max_history_item_length:
                raise ValidationAppError(
                    message=(
                        f"Conversation history item at index {idx} exceeds maximum allowed length of "
                        f"{self._settings.chat_max_history_item_length} characters."
                    ),
                    details={
                        "field": f"conversation_history.{idx}.content",
                        "max_length": self._settings.chat_max_history_item_length,
                    },
                )

    def _load_or_create_conversation(self, conversation_id: str | None) -> tuple[ConversationModel | None, list[LLMMessage]]:
        if not conversation_id or self._db is None:
            return None, []

        conv = self._db.get(ConversationModel, conversation_id)
        if conv is None:
            conv = ConversationModel(id=conversation_id, owner_id=self._owner_id)
            self._db.add(conv)
            self._db.commit()
            self._db.refresh(conv)
            return conv, []

        if conv.owner_id != self._owner_id:
            raise ForbiddenError("You do not have permission to access this conversation.")

        history = [LLMMessage(role=m.role, content=m.content) for m in conv.messages]
        return conv, history

    def _persist_turn(
        self,
        conv: ConversationModel | None,
        user_message: str,
        model_reply: str,
        summary_text: str | None,
    ) -> None:
        if conv is None or self._db is None:
            return
        self._db.add(MessageModel(conversation_id=conv.id, role="user", content=user_message))
        self._db.add(MessageModel(conversation_id=conv.id, role="model", content=model_reply))
        if summary_text:
            conv.summary = summary_text
        self._db.add(conv)
        self._db.commit()

    async def _prepare_turn(self, request: ChatRequest):
        self._validate_limits(request)
        inspect_prompt_injection(request.message)

        rendered = self._prompt_manager.render(
            "chat",
            {"message": request.message},
            system_instruction_override=request.system_instruction,
        )

        conv, stored_history = self._load_or_create_conversation(request.conversation_id)
        base_history = [
            LLMMessage(role=msg.role.value, content=msg.content)
            for msg in request.conversation_history
        ] or stored_history

        prepared_ctx: PreparedContext = await self._context_manager.prepare_history(
            base_history,
            llm_client=self._llm_client,
            prompt_manager=self._prompt_manager,
            model=request.model,
            enable_summarization=request.summarize_history,
        )

        contents: list[LLMMessage] = [
            *prepared_ctx.messages,
            LLMMessage(role="user", content=rendered.user_prompt),
        ]

        model_config = get_module_model_config(
            self._settings,
            "chat",
            model=request.model,
            temperature=request.temperature,
            top_p=request.top_p,
            max_output_tokens=request.max_output_tokens,
        )
        return rendered, contents, model_config, conv, prepared_ctx

    async def generate_chat_reply(self, request: ChatRequest) -> ChatResponse:
        """Process a chat request with optional history summarization and persistence."""
        rendered, contents, model_config, conv, prepared_ctx = await self._prepare_turn(request)

        llm_response = await self._llm_client.generate_response(
            contents=contents,
            system_instruction=rendered.system_prompt,
            model_config=model_config,
            module="chat",
            enable_web_search=request.use_web_search,
        )

        self._persist_turn(conv, request.message, llm_response.text, prepared_ctx.summary_text)

        web_sources = [
            WebSearchSource(title=src.title, url=src.url)
            for src in getattr(llm_response, "web_sources", [])
        ]
        search_queries = list(getattr(llm_response, "search_queries", []))

        return ChatResponse(
            success=True,
            response=llm_response.text,
            model=llm_response.model,
            usage=llm_response.usage,
            usage_is_estimated=getattr(llm_response, "usage_is_estimated", False),
            conversation_id=conv.id if conv is not None else request.conversation_id,
            history_summarized=prepared_ctx.summarized,
            context_note=prepared_ctx.note,
            web_sources=web_sources,
            search_queries=search_queries,
        )

    async def stream_chat_reply(self, request: ChatRequest) -> AsyncIterator[str]:
        """Yield Server-Sent Events (SSE) streaming Gemini output chunks."""
        try:
            rendered, contents, model_config, conv, prepared_ctx = await self._prepare_turn(request)
        except AppException as exc:
            yield _sse_event(
                "error",
                {"code": exc.error_code, "message": exc.message},
            )
            return

        yield _sse_event(
            "meta",
            {
                "model": model_config.model,
                "conversation_id": conv.id if conv is not None else request.conversation_id,
                "history_summarized": prepared_ctx.summarized,
                "context_note": prepared_ctx.note,
                "web_search": request.use_web_search,
            },
        )

        full_parts: list[str] = []
        try:
            async for chunk in self._llm_client.stream_response(
                contents=contents,
                system_instruction=rendered.system_prompt,
                model_config=model_config,
                module="chat",
                enable_web_search=request.use_web_search,
            ):
                if chunk.text:
                    full_parts.append(chunk.text)
                    yield _sse_event("delta", {"text": chunk.text})
                if chunk.done:
                    full_reply = "".join(full_parts).strip()
                    if full_reply:
                        self._persist_turn(conv, request.message, full_reply, prepared_ctx.summary_text)
                    yield _sse_event(
                        "done",
                        {
                            "model": chunk.model or model_config.model,
                            "usage": chunk.usage.model_dump() if chunk.usage else None,
                            "usage_is_estimated": chunk.usage_is_estimated,
                            "estimated_cost_usd": (
                                chunk.estimated_cost.total_cost_usd
                                if chunk.estimated_cost and chunk.estimated_cost.configured
                                else None
                            ),
                            "web_sources": [
                                {"title": s.title, "url": s.url}
                                for s in getattr(chunk, "web_sources", [])
                            ],
                            "search_queries": list(getattr(chunk, "search_queries", [])),
                        },
                    )
        except AppException as exc:
            yield _sse_event("error", {"code": exc.error_code, "message": exc.message})
        except Exception as exc:  # pragma: no cover - defensive SSE error boundary
            logger.error("Unexpected SSE stream error: %s", type(exc).__name__)
            yield _sse_event(
                "error",
                {"code": "STREAM_ERROR", "message": "Streaming failed unexpectedly."},
            )
