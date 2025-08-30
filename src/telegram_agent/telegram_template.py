"""Telegram template for agents library integration."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Type

from pydantic import BaseModel, Field

# Direct imports from the installed agents package (no fallback checks)
from agents.templates.default.base import TemplateBase
from agents.core.config import config_manager
from agents.core.llm_runner import LLMRunner


class TelegramResponse(BaseModel):
    """Structured response for Telegram messages."""

    response: str = Field(description="The response message to send")
    tone: str = Field(
        description="Tone of the response (professional, friendly, urgent)"
    )
    action_required: bool = Field(description="Whether this message requires follow-up")
    priority: str = Field(description="Priority level (low, medium, high)")


class TelegramMessageTemplate(TemplateBase):
    """Template for processing Telegram messages with LLM."""

    provider: str = "openai"
    model: str = "gpt-4o-mini"

    def __init__(self, **kwargs):
        # Get LLM config from global config
        global_llm = config_manager.get_llm_config()
        self.provider = kwargs.get("provider", global_llm.get("provider", "openai"))
        self.model = kwargs.get("model", global_llm.get("model", "gpt-4o-mini"))

        super().__init__(**kwargs)

    @property
    def response_model(self) -> Type[BaseModel]:
        """Return response model for structured output."""
        return TelegramResponse

    @property
    def template_path(self) -> Path:
        """Path to telegram template file."""
        return config_manager.get_template_path("telegram")

    def process_telegram_message(
        self,
        message_text: str,
        user_name: str,
        chat_title: str | None = None,
        folder: str | None = None,
    ) -> TelegramResponse | None:
        """Process a Telegram message and return structured response."""

        # Build context for the LLM
        context = self._build_message_context(
            message_text, user_name, chat_title, folder
        )

        # Use structured LLM call
        result = LLMRunner.call_structured(
            provider=self.provider,
            model=self.model,
            prompt=context,
            response_model=self.response_model,
        )

        return result

    def _build_message_context(
        self,
        message_text: str,
        user_name: str,
        chat_title: str | None,
        folder: str | None,
    ) -> str:
        """Build context prompt for Telegram message processing."""

        context_parts = [
            "You are a helpful Telegram bot assistant.",
            "Generate an appropriate response to the user's message.",
            "",
            f"User: {user_name}",
        ]

        if chat_title:
            context_parts.append(f"Chat: {chat_title}")

        if folder:
            context_parts.append(f"Category: {folder}")

        context_parts.extend(
            [
                "",
                f"Message: {message_text}",
                "",
                "Guidelines:",
                "- Keep responses under 200 characters",
                "- Be professional but friendly",
                "- Acknowledge the message content appropriately",
            ]
        )

        if folder == "alerts":
            context_parts.append("- Show urgency for alerts")
        elif folder == "important":
            context_parts.append("- Indicate priority handling")

        context_parts.extend(
            [
                "",
                "Return a JSON response with:",
                "- response: your message text",
                "- tone: professional/friendly/urgent",
                "- action_required: true/false if follow-up needed",
                "- priority: low/medium/high based on content",
            ]
        )

        return "\n".join(context_parts)


def create_telegram_template(**kwargs) -> TelegramMessageTemplate:
    """Factory function to create a telegram template processor (agents required)."""
    return TelegramMessageTemplate(**kwargs)
