from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from app.config import Settings
from app.core.llm_client import GeminiClient, LLMMessage
from app.core.model_config import get_module_model_config
from app.core.prompt_manager import PromptManager


@dataclass(frozen=True, slots=True)
class PreparedContext:
    """History prepared for the model, optionally condensed via LLM summarization."""

    messages: list[LLMMessage]
    summarized: bool
    messages_summarized: int
    summary_text: str | None = None
    note: str | None = None


class ConversationContextManager:
    """Manages long conversation histories via configurable summarization."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def prepare_history(
        self,
        history: Sequence[LLMMessage],
        *,
        llm_client: GeminiClient,
        prompt_manager: PromptManager,
        model: str | None = None,
        enable_summarization: bool = True,
    ) -> PreparedContext:
        """Keep recent messages verbatim and summarize older turns when exceeding threshold."""
        threshold = self._settings.chat_summarize_threshold_messages
        keep_recent = min(self._settings.chat_keep_recent_messages, threshold)

        if not enable_summarization or len(history) <= threshold or len(history) <= keep_recent:
            return PreparedContext(
                messages=list(history),
                summarized=False,
                messages_summarized=0,
            )

        older = history[:-keep_recent]
        recent = list(history[-keep_recent:])

        transcript_lines = [
            f"{'User' if msg.role == 'user' else 'Assistant'}: {msg.content}"
            for msg in older
        ]
        rendered = prompt_manager.render(
            "conversation_summarize",
            {"transcript": "\n".join(transcript_lines)},
        )
        model_config = get_module_model_config(
            self._settings,
            "summarization",
            model=model,
            max_output_tokens=min(600, self._settings.gemini_default_max_output_tokens),
        )

        summary_response = await llm_client.generate_response(
            contents=rendered.user_prompt,
            system_instruction=rendered.system_prompt,
            model_config=model_config,
            module="summarization",
        )
        summary_text = summary_response.text.strip()

        condensed_messages = [
            LLMMessage(
                role="user",
                content=(
                    "[Condensed summary of earlier conversation turns; minor details may be omitted]\n"
                    f"{summary_text}"
                ),
            ),
            LLMMessage(
                role="model",
                content="Understood. I will use this summary alongside the recent messages.",
            ),
            *recent,
        ]

        return PreparedContext(
            messages=condensed_messages,
            summarized=True,
            messages_summarized=len(older),
            summary_text=summary_text,
            note=(
                f"Summarized {len(older)} earlier message(s) while preserving the {len(recent)} "
                "most recent turn(s). Summarization condenses context and may omit minor details."
            ),
        )
