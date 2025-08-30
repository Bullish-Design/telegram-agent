"""Telegram template for agents library integration."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Type

from pydantic import BaseModel, Field, ConfigDict

# Import agents library components
from agents.templates.default.base import TemplateBase
from agents.core.config import config_manager
from agents.core.llm_runner import LLMRunner


class TelegramResponse(BaseModel):
    """Structured response for Telegram messages."""

    response: str = Field(description="The response message to send", max_length=200)
    tone: str = Field(description="Tone of the response (professional, friendly, urgent, casual)")
    action_required: bool = Field(description="Whether this message requires follow-up")
    priority: str = Field(description="Priority level (low, medium, high, critical)")
    confidence: float = Field(default=0.8, ge=0.0, le=1.0, description="AI confidence in response")


class TelegramMessageTemplate(TemplateBase):
    """Template for processing Telegram messages with LLM using agents library."""

    # allow arbitrary types if needed (LLMRunner, etc.)
    model_config = ConfigDict(arbitrary_types_allowed=True)

    # declare fields as Pydantic model fields (ensures __pydantic_fields_set__ is created)
    provider: str = Field(default="openai", description="LLM provider")
    model: str = Field(default="gpt-5-mini", description="LLM model name")
    max_tokens: int = Field(default=200, ge=1, description="Max tokens for LLM")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="Sampling temperature for LLM")

    # Keep TemplateBase-defined fields (include, exclude, etc.) inherited.

    def model_post_init(self, __context: dict | None = None) -> None:
        """
        Pydantic v2 post-init hook called after BaseModel initialization completes.
        Use this for coordination/side-effects that must run after pydantic has
        finished constructing the model (so internals like __pydantic_fields_set__
        exist).
        """
        try:
            # coordinate with agents config manager (non-blocking)
            config_manager.reload_config()
            config = config_manager.config
            """
            config_manager.update_llm_config(
                provider=self.provider,
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            )
            """
            logging.info(f"Coordinated agents config: {self.provider}/{self.model}")
        except Exception as e:
            logging.warning(f"Could not coordinate agents config in template: {e}")

    def _coordinate_agents_config(self) -> None:
        """Coordinate configuration with agents config manager."""
        try:
            # Update agents config with our LLM settings
            config_manager.reload_config()
            config = config_manager.config
            """
            config_manager.update_llm_config(
                provider=self.provider,
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            )
            """
            logging.info(f"Coordinated agents config: {self.provider}/{self.model}")
        except Exception as e:
            logging.warning(f"Could not coordinate agents config: {e}")

    @property
    def response_model(self) -> Type[BaseModel]:
        """Return response model for structured output."""
        return TelegramResponse

    @property
    def template_path(self) -> Path:
        """Path to telegram template file."""
        # Use agents config manager to get template path
        try:
            return config_manager.get_template_path("telegram")
        except Exception:
            # Fallback to current directory
            return Path(__file__).parent / "telegram_template.md"

    def process_telegram_message(
        self,
        message_text: str,
        user_name: str,
        chat_title: str | None = None,
        folder: str | None = None,
    ) -> TelegramResponse | None:
        """Process a Telegram message and return structured response."""

        try:
            # Build context for the LLM
            context = self._build_message_context(message_text, user_name, chat_title, folder)

            logging.info(f"Processing telegram message with {self.provider}/{self.model}")

            # Use agents LLMRunner for structured LLM call
            result = LLMRunner.call_structured(
                provider=self.provider,
                model=self.model,
                prompt=context,
                response_model=self.response_model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            )

            if isinstance(result, TelegramResponse):
                logging.info(f"LLM response generated: {result.response[:50]}...")
                return result

            # If result is dict, convert to TelegramResponse
            if isinstance(result, dict):
                return TelegramResponse.model_validate(result)

            logging.warning(f"Unexpected LLM result type: {type(result)}")
            return None

        except Exception as e:
            logging.error(f"LLM generation failed: {e}")
            return None

    def _build_message_context(
        self,
        message_text: str,
        user_name: str,
        chat_title: str | None,
        folder: str | None,
    ) -> str:
        """Build context prompt for Telegram message processing."""

        context_parts = [
            "You are a professional Telegram bot assistant.",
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
                "- Be professional but appropriately friendly",
                "- Acknowledge the message content meaningfully",
                "- Match urgency and tone to the category",
            ]
        )

        # Add category-specific guidance
        if folder == "alerts":
            context_parts.append("- Show urgency and immediate attention for alerts")
        elif folder == "important":
            context_parts.append("- Indicate priority handling for important messages")
        elif folder == "emergency":
            context_parts.append("- Express immediate action for emergency messages")

        context_parts.extend(
            [
                "",
                "Return a JSON response with exactly these fields:",
                "- response: your message text (max 200 characters)",
                "- tone: 'professional', 'friendly', 'urgent', or 'casual'",
                "- action_required: true/false if follow-up needed",
                "- priority: 'low', 'medium', 'high', or 'critical'",
                "- confidence: float between 0.0 and 1.0",
                "",
                "Return ONLY valid JSON, no other text or formatting.",
            ]
        )

        return "\n".join(context_parts)

    def get_template_variables(self) -> dict[str, str]:
        """Get template variables for agents framework."""
        return {
            "user_name": "Telegram User",
            "chat_title": "Telegram Chat",
            "folder": "general",
            "message_text": "Sample message",
        }

    async def process_message_async(
        self,
        message_text: str,
        user_name: str,
        chat_title: str | None = None,
        folder: str | None = None,
    ) -> TelegramResponse | None:
        """Async version of message processing."""
        return self.process_telegram_message(
            message_text=message_text,
            user_name=user_name,
            chat_title=chat_title,
            folder=folder,
        )


def create_telegram_template(**kwargs) -> TelegramMessageTemplate:
    """Factory function to create a telegram template processor."""
    return TelegramMessageTemplate(**kwargs)


def verify_agents_integration() -> bool:
    """Verify agents library integration is working."""
    try:
        # Test config manager
        if config_manager.base_dir is None:
            raise ValueError("Agents config manager base directory is not set")
        # config_manager.get_base_directory()

        ## Test LLMRunner
        # LLMRunner.get_available_providers()

        # Test template system
        template = create_telegram_template()
        template.get_template_variables()

        logging.info("Agents integration verified successfully")
        return True

    except Exception as e:
        logging.error(f"Agents integration verification failed: {e}")
        return False
