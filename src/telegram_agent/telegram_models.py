"""Telegram bot models using comprehensive Pydantic patterns."""

from __future__ import annotations

import json
import logging
import time
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

import httpx
from pydantic import (
    BaseModel,
    Field,
    computed_field,
    field_validator,
    ConfigDict,
)
from pydantic_settings import BaseSettings
from telegram import Bot


class ChatType(str, Enum):
    """Telegram chat types."""

    PRIVATE = "private"
    GROUP = "group"
    SUPERGROUP = "supergroup"
    CHANNEL = "channel"


class MessageFolder(str, Enum):
    """Predefined message folders."""

    IMPORTANT = "important"
    ALERTS = "alerts"
    URGENT = "urgent"
    EMERGENCY = "emergency"
    # IDEAS = "ideas"
    # PROJECTS = "projects"
    # RESEARCH = "research"


class ResponseTone(str, Enum):
    """LLM response tones."""

    PROFESSIONAL = "professional"
    FRIENDLY = "friendly"
    URGENT = "urgent"
    CASUAL = "casual"
    CONCISE = "concise"


class Priority(str, Enum):
    """Message priority levels."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class TelegramBotConfig(BaseSettings):
    """Telegram bot configuration using Pydantic BaseSettings."""

    model_config = ConfigDict(env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore")

    # Telegram configuration
    telegram_token: str = Field(description="Telegram bot API token from BotFather")
    webhook_url: str = Field(description="Base URL for webhook endpoint (HTTPS required)")

    # File paths
    log_file: Path = Field(default=Path("telegram_messages.jsonl"), description="Path to message log file")

    # Bot behavior
    monitored_folders: set[MessageFolder] = Field(
        default={MessageFolder.IMPORTANT, MessageFolder.ALERTS},
        description="Folders that trigger automatic responses",
    )

    # LLM configuration
    llm_provider: str = Field(default="openai", description="LLM provider")
    llm_model: str = Field(default="gpt-5-mini", description="LLM model name")
    llm_max_tokens: int = Field(default=200, ge=50, le=1000)
    llm_temperature: float = Field(default=0.7, ge=0.0, le=2.0)

    # Response templates with validation
    response_templates: dict[str, str] = Field(
        default_factory=lambda: {
            "default": "Message received and logged. Processing...",
            "important": "Priority message flagged for immediate processing.",
            "alerts": "Alert received. Taking immediate action.",
            "emergency": "EMERGENCY: Critical alert detected. Responding now.",
        }
    )

    @field_validator("webhook_url")
    @classmethod
    def validate_webhook_url(cls, v: str) -> str:
        """Ensure webhook URL is HTTPS for production."""
        if v.startswith("http://localhost") or v.startswith("http://127.0.0.1"):
            return v.rstrip("/")
        if not v.startswith("https://"):
            raise ValueError("Webhook URL must use HTTPS for production")
        return v.rstrip("/")

    @field_validator("response_templates")
    @classmethod
    def validate_templates(cls, v: dict[str, str]) -> dict[str, str]:
        """Validate response templates."""
        for key, template in v.items():
            if len(template) > 200:
                raise ValueError(f"Template '{key}' exceeds 200 characters")
        return v


class TelegramUser(BaseModel):
    """Enhanced Telegram user model with validation."""

    model_config = ConfigDict(str_strip_whitespace=True)

    id: int = Field(description="Unique user identifier")
    is_bot: bool = Field(default=False)
    first_name: str = Field(min_length=1, description="User's first name")
    last_name: str | None = Field(default=None)
    username: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_]{5,32}$", description="Username without @")
    language_code: str | None = Field(default=None, pattern=r"^[a-z]{2}(-[A-Z]{2})?$", description="IETF language tag")

    @computed_field
    @property
    def display_name(self) -> str:
        """Computed display name for user."""
        if self.username:
            return f"@{self.username}"
        parts = [self.first_name]
        if self.last_name:
            parts.append(self.last_name)
        return " ".join(parts)


class TelegramChat(BaseModel):
    """Enhanced Telegram chat model."""

    model_config = ConfigDict(str_strip_whitespace=True)

    id: int = Field(description="Unique chat identifier")
    type: ChatType = Field(description="Chat type")
    title: str | None = Field(default=None, max_length=255)
    username: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_]{5,32}$")
    first_name: str | None = Field(default=None, max_length=64)
    last_name: str | None = Field(default=None, max_length=64)

    @computed_field
    @property
    def display_name(self) -> str:
        """Computed display name for chat."""
        if self.title:
            return self.title
        if self.username:
            return f"@{self.username}"
        names = [name for name in [self.first_name, self.last_name] if name]
        return " ".join(names) if names else f"Chat {self.id}"

    @computed_field
    @property
    def is_group_chat(self) -> bool:
        """Check if this is a group chat."""
        return self.type in (ChatType.GROUP, ChatType.SUPERGROUP)


class TelegramMessage(BaseModel):
    """Enhanced Telegram message model with validation."""

    model_config = ConfigDict(str_strip_whitespace=True, populate_by_name=True)

    message_id: int = Field(description="Unique message identifier")
    from_user: TelegramUser | None = Field(alias="from", default=None)
    chat: TelegramChat = Field(description="Chat where message was sent")
    date: int = Field(description="Unix timestamp")
    text: str | None = Field(default=None, max_length=4096)
    caption: str | None = Field(default=None, max_length=1024)

    @computed_field
    @property
    def message_text(self) -> str:
        """Get the main text content of the message."""
        return self.text or self.caption or ""

    @computed_field
    @property
    def timestamp(self) -> datetime:
        """Convert Unix timestamp to datetime."""
        return datetime.fromtimestamp(self.date)

    @computed_field
    @property
    def has_content(self) -> bool:
        """Check if message has text content."""
        return bool(self.message_text.strip())


class TelegramUpdate(BaseModel):
    """Telegram update model with validation."""

    update_id: int = Field(description="Update identifier")
    message: TelegramMessage | None = None
    edited_message: TelegramMessage | None = None
    channel_post: TelegramMessage | None = None
    edited_channel_post: TelegramMessage | None = None

    @computed_field
    @property
    def effective_message(self) -> TelegramMessage | None:
        """Get the effective message from any update type."""
        return self.message or self.edited_message or self.channel_post or self.edited_channel_post


class MessageLogEntry(BaseModel):
    """Comprehensive message log entry with validation."""

    model_config = ConfigDict(str_strip_whitespace=True, json_encoders={datetime: lambda dt: dt.isoformat()})

    # Core identifiers
    timestamp: datetime = Field(default_factory=datetime.now)
    update_id: int = Field(description="Telegram update ID")
    message_id: int = Field(description="Telegram message ID")

    # User and chat info
    user_id: int | None = Field(default=None, description="Sender user ID")
    chat_id: int = Field(description="Chat ID where message was sent")
    chat_type: ChatType = Field(description="Type of chat")
    chat_title: str | None = Field(default=None, description="Chat title if available")

    # Message content
    message_text: str | None = Field(default=None, description="Message text content")
    message_length: int = Field(default=0, ge=0, description="Text length in characters")

    # Processing results
    folder_detected: MessageFolder | None = Field(default=None, description="Detected message folder/category")
    llm_response: str | None = Field(default=None, description="Generated LLM response")
    response_tone: ResponseTone | None = Field(default=None)
    response_priority: Priority | None = Field(default=None)
    auto_response_sent: bool = Field(default=False)
    processing_time_ms: int = Field(default=0, ge=0)

    # Error tracking
    error_message: str | None = Field(default=None)

    @computed_field
    @property
    def is_monitored(self) -> bool:
        """Check if message was in a monitored folder."""
        return self.folder_detected is not None

    @computed_field
    @property
    def processing_duration(self) -> str:
        """Human-readable processing duration."""
        if self.processing_time_ms < 1000:
            return f"{self.processing_time_ms}ms"
        return f"{self.processing_time_ms / 1000:.1f}s"


class FolderDetector(BaseModel):
    """Enhanced folder detection with Pydantic validation."""

    monitored_folders: set[MessageFolder] = Field(description="Set of folders to monitor")
    folder_keywords: dict[MessageFolder, set[str]] = Field(
        default_factory=lambda: {
            MessageFolder.IMPORTANT: {"important", "priority", "urgent"},
            MessageFolder.ALERTS: {"alert", "warning", "error", "down", "failure"},
            MessageFolder.URGENT: {"urgent", "asap", "immediate", "now"},
            MessageFolder.EMERGENCY: {"emergency", "critical", "crisis", "help"},
        }
    )

    def detect_folder(self, message: TelegramMessage) -> MessageFolder | None:
        """Detect message folder with comprehensive keyword matching."""
        text_content = message.message_text.lower()
        chat_title = message.chat.display_name.lower()
        combined_text = f"{text_content} {chat_title}"

        # Score folders by keyword matches
        folder_scores: dict[MessageFolder, int] = {}

        for folder in self.monitored_folders:
            keywords = self.folder_keywords.get(folder, set())
            score = sum(1 for keyword in keywords if keyword in combined_text)
            if score > 0:
                folder_scores[folder] = score

        # Return highest scoring folder
        if folder_scores:
            return max(folder_scores.items(), key=lambda x: x[1])[0]

        return None


class MessageLogger(BaseModel):
    """Enhanced message logger with validation."""

    log_file: Path = Field(description="Path to log file")

    model_config = ConfigDict(arbitrary_types_allowed=True)

    def __init__(self, **data):
        super().__init__(**data)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

    async def log_message(self, entry: MessageLogEntry) -> None:
        """Log message with structured validation."""
        try:
            # Validate entry before logging
            validated_entry = MessageLogEntry.model_validate(entry.model_dump())

            with open(self.log_file, "a", encoding="utf-8") as f:
                json_data = validated_entry.model_dump_json(exclude_none=True)
                f.write(json_data + "\n")

            logging.info(f"Logged message {entry.message_id} in {entry.processing_duration}")

        except Exception as e:
            logging.error(f"Failed to log message: {e}")


class TelegramBotService(BaseModel):
    """Enhanced bot service with agents integration."""

    model_config = ConfigDict(arbitrary_types_allowed=True)

    settings: TelegramBotConfig = Field(description="Bot configuration")
    bot: Bot = Field(description="Telegram bot instance")
    http_client: httpx.AsyncClient = Field(description="HTTP client")

    folder_detector: FolderDetector = Field(description="Folder detection service")
    message_logger: MessageLogger = Field(description="Message logging service")

    # Agents template integration
    telegram_template: Any = Field(description="Agents telegram template")

    def __init__(self, settings: TelegramBotConfig, **data):
        # Initialize basic components
        bot = Bot(token=settings.telegram_token)
        http_client = httpx.AsyncClient()
        folder_detector = FolderDetector(monitored_folders=settings.monitored_folders)
        message_logger = MessageLogger(log_file=settings.log_file)

        # Initialize agents template with config coordination
        from .telegram_template import create_telegram_template

        telegram_template = create_telegram_template(
            provider=settings.llm_provider,
            model=settings.llm_model,
            max_tokens=settings.llm_max_tokens,
            temperature=settings.llm_temperature,
        )

        super().__init__(
            settings=settings,
            bot=bot,
            http_client=http_client,
            folder_detector=folder_detector,
            message_logger=message_logger,
            telegram_template=telegram_template,
            **data,
        )

    async def setup_webhook(self) -> None:
        """Configure Telegram webhook."""
        webhook_url = f"{self.settings.webhook_url}/webhook"
        await self.bot.set_webhook(url=webhook_url)
        logging.info(f"Webhook configured: {webhook_url}")

    async def process_update(self, update_data: dict[str, Any]) -> None:
        """Process incoming update with validation."""
        start_time = time.time()

        try:
            update = TelegramUpdate.model_validate(update_data)
            message = update.effective_message

            if message and message.has_content:
                await self._handle_message(message, update.update_id, start_time)

        except Exception as e:
            logging.error(f"Update processing failed: {e}")

    async def _handle_message(self, message: TelegramMessage, update_id: int, start_time: float) -> None:
        """Handle individual message with comprehensive logging."""
        folder = self.folder_detector.detect_folder(message)

        log_entry = MessageLogEntry(
            update_id=update_id,
            message_id=message.message_id,
            user_id=message.from_user.id if message.from_user else None,
            chat_id=message.chat.id,
            chat_type=message.chat.type,
            chat_title=message.chat.display_name,
            message_text=message.message_text,
            message_length=len(message.message_text),
            folder_detected=folder,
        )

        # Generate response for monitored folders using agents template
        if folder in self.settings.monitored_folders:
            try:
                user_name = message.from_user.display_name if message.from_user else "User"

                # Use agents template for LLM response
                llm_response = self.telegram_template.process_telegram_message(
                    message_text=message.message_text,
                    user_name=user_name,
                    chat_title=message.chat.display_name,
                    folder=folder.value if folder else None,
                )

                if llm_response:
                    await self.bot.send_message(
                        chat_id=message.chat.id,
                        text=llm_response.response,
                        reply_to_message_id=message.message_id,
                    )

                    log_entry.llm_response = llm_response.response
                    log_entry.response_tone = ResponseTone(llm_response.tone)
                    log_entry.response_priority = Priority(llm_response.priority)
                    log_entry.auto_response_sent = True

                    logging.info(f"LLM response sent: {llm_response.response[:50]}...")
                else:
                    # Fallback to template
                    await self._send_template_response(message, folder, log_entry)

            except Exception as e:
                logging.error(f"LLM response failed: {e}")
                # Fallback to template
                await self._send_template_response(message, folder, log_entry)

        # Calculate processing time
        processing_time = time.time() - start_time
        log_entry.processing_time_ms = int(processing_time * 1000)

        await self.message_logger.log_message(log_entry)

    async def _send_template_response(
        self, message: TelegramMessage, folder: MessageFolder | None, log_entry: MessageLogEntry
    ) -> None:
        """Send fallback template response."""
        template_key = folder.value if folder and folder.value in self.settings.response_templates else "default"
        template_response = self.settings.response_templates[template_key]

        await self.bot.send_message(
            chat_id=message.chat.id,
            text=template_response,
            reply_to_message_id=message.message_id,
        )

        log_entry.llm_response = template_response
        log_entry.auto_response_sent = True
        logging.info(f"Template response sent: {template_response}")

    async def shutdown(self) -> None:
        """Clean shutdown with resource cleanup."""
        await self.http_client.aclose()
        logging.info("Bot service shutdown complete")
