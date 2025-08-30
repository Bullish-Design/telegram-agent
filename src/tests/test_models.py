#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "pytest>=7.0.0",
#     "pytest-asyncio>=0.21.0",
#     "pydantic>=2.5.0",
# ]
# ///

"""Test suite for Telegram bot Pydantic models."""

from __future__ import annotations

import pytest
from datetime import datetime
from pydantic import ValidationError

from telegram_agent.telegram_models import (
    TelegramBotConfig,
    TelegramUser,
    TelegramChat,
    TelegramMessage,
    TelegramUpdate,
    MessageLogEntry,
    LLMResponse,
    ChatType,
    MessageFolder,
    ResponseTone,
    Priority,
    FolderDetector,
)


class TestTelegramBotSettings:
    """Test configuration validation."""

    def test_valid_settings(self):
        """Test valid configuration."""
        settings = TelegramBotConfig(
            telegram_token="123456789:ABC-DEF1234ghIkl-zyx57W2v1u123ew11",
            webhook_base_url="https://example.com",
        )
        assert settings.telegram_token.startswith("123456789:")
        assert settings.webhook_url == "https://example.com"

    def test_webhook_url_validation(self):
        """Test webhook URL must be HTTPS."""
        with pytest.raises(ValidationError, match="must use HTTPS"):
            TelegramBotConfig(
                telegram_token="123:token", webhook_base_url="http://example.com"
            )

    def test_response_template_length(self):
        """Test response template length validation."""
        long_template = "x" * 201
        with pytest.raises(ValidationError, match="exceeds 200 characters"):
            TelegramBotConfig(
                telegram_token="123:token",
                webhook_base_url="https://example.com",
                response_templates={"test": long_template},
            )

    def test_llm_parameter_ranges(self):
        """Test LLM parameter validation."""
        with pytest.raises(ValidationError):
            TelegramBotConfig(
                telegram_token="123:token",
                webhook_base_url="https://example.com",
                llm_temperature=3.0,  # > 2.0
            )


class TestTelegramUser:
    """Test user model validation."""

    def test_valid_user(self):
        """Test valid user creation."""
        user = TelegramUser(
            id=123456789, first_name="John", last_name="Doe", username="johndoe"
        )
        assert user.display_name == "@johndoe"

    def test_display_name_without_username(self):
        """Test display name generation."""
        user = TelegramUser(id=123, first_name="Jane", last_name="Smith")
        assert user.display_name == "Jane Smith"

    def test_username_validation(self):
        """Test username pattern validation."""
        with pytest.raises(ValidationError):
            TelegramUser(id=123, first_name="Test", username="ab")  # Too short

    def test_language_code_validation(self):
        """Test language code pattern."""
        valid_user = TelegramUser(id=123, first_name="Test", language_code="en-US")
        assert valid_user.language_code == "en-US"

        with pytest.raises(ValidationError):
            TelegramUser(id=123, first_name="Test", language_code="invalid")


class TestTelegramChat:
    """Test chat model validation."""

    def test_group_chat_detection(self):
        """Test group chat identification."""
        group_chat = TelegramChat(id=-123456, type=ChatType.GROUP, title="Test Group")
        assert group_chat.is_group_chat is True
        assert group_chat.display_name == "Test Group"

        private_chat = TelegramChat(id=123456, type=ChatType.PRIVATE, first_name="John")
        assert private_chat.is_group_chat is False


class TestTelegramMessage:
    """Test message model validation."""

    def test_message_text_computation(self):
        """Test message text extraction."""
        # Text message
        msg1 = TelegramMessage(
            message_id=1,
            chat=TelegramChat(id=123, type=ChatType.PRIVATE),
            date=1640995200,
            text="Hello world",
        )
        assert msg1.message_text == "Hello world"
        assert msg1.has_content is True

        # Caption message
        msg2 = TelegramMessage(
            message_id=2,
            chat=TelegramChat(id=123, type=ChatType.PRIVATE),
            date=1640995200,
            caption="Photo caption",
        )
        assert msg2.message_text == "Photo caption"

    def test_timestamp_conversion(self):
        """Test Unix timestamp conversion."""
        message = TelegramMessage(
            message_id=1,
            chat=TelegramChat(id=123, type=ChatType.PRIVATE),
            date=1641016201,  # 2022-01-01 00:00:00 UTC
        )
        print(
            f"\nmessage.timestamp: {message.timestamp}\n    Message year: {message.timestamp.year}\n    Message month: {message.timestamp.month}\n    Message day: {message.timestamp.day}\n"
        )
        assert message.timestamp.year == 2022
        assert message.timestamp.month == 1
        assert message.timestamp.day == 1


class TestTelegramUpdate:
    """Test update model."""

    def test_effective_message_detection(self):
        """Test effective message extraction."""
        message = TelegramMessage(
            message_id=1,
            chat=TelegramChat(id=123, type=ChatType.PRIVATE),
            date=1640995200,
            text="Test",
        )

        update = TelegramUpdate(update_id=1, message=message)
        assert update.effective_message == message

        update_edited = TelegramUpdate(update_id=2, edited_message=message)
        assert update_edited.effective_message == message


class TestLLMResponse:
    """Test LLM response validation."""

    def test_valid_response(self):
        """Test valid LLM response."""
        response = LLMResponse(
            response="Alert acknowledged",
            tone=ResponseTone.URGENT,
            action_required=True,
            priority=Priority.HIGH,
        )
        assert response.confidence == 0.8  # Default value

    def test_response_length_validation(self):
        """Test response length constraints."""
        with pytest.raises(ValidationError):
            LLMResponse(
                response="x" * 201,  # Too long
                tone=ResponseTone.PROFESSIONAL,
                action_required=False,
                priority=Priority.LOW,
            )


class TestMessageLogEntry:
    """Test log entry validation."""

    def test_computed_fields(self):
        """Test computed properties."""
        entry = MessageLogEntry(
            update_id=1,
            message_id=123,
            chat_id=456,
            chat_type=ChatType.GROUP,
            folder_detected=MessageFolder.ALERTS,
            processing_time_ms=1500,
        )

        assert entry.is_monitored is True
        assert entry.processing_duration == "1.5s"

        entry_fast = MessageLogEntry(
            update_id=2,
            message_id=124,
            chat_id=456,
            chat_type=ChatType.PRIVATE,
            processing_time_ms=250,
        )
        assert entry_fast.processing_duration == "250ms"


class TestFolderDetector:
    """Test folder detection logic."""

    def test_keyword_detection(self):
        """Test folder detection by keywords."""
        detector = FolderDetector(
            monitored_folders={MessageFolder.ALERTS, MessageFolder.IMPORTANT}
        )

        # Alert detection
        alert_message = TelegramMessage(
            message_id=1,
            chat=TelegramChat(id=123, type=ChatType.PRIVATE),
            date=1640995200,
            text="Server is down! Critical error detected.",
        )
        assert detector.detect_folder(alert_message) == MessageFolder.ALERTS

        # Important detection
        important_message = TelegramMessage(
            message_id=2,
            chat=TelegramChat(id=123, type=ChatType.GROUP, title="Important Updates"),
            date=1640995200,
            text="Budget meeting tomorrow",
        )
        assert detector.detect_folder(important_message) == MessageFolder.IMPORTANT

    def test_no_folder_detected(self):
        """Test when no folder matches."""
        detector = FolderDetector(monitored_folders={MessageFolder.ALERTS})

        normal_message = TelegramMessage(
            message_id=1,
            chat=TelegramChat(id=123, type=ChatType.PRIVATE),
            date=1640995200,
            text="How's the weather?",
        )
        assert detector.detect_folder(normal_message) is None

    def test_multiple_folder_scoring(self):
        """Test highest scoring folder selection."""
        detector = FolderDetector(
            monitored_folders={MessageFolder.ALERTS, MessageFolder.EMERGENCY}
        )

        # Should detect EMERGENCY (more specific keywords)
        emergency_message = TelegramMessage(
            message_id=1,
            chat=TelegramChat(id=123, type=ChatType.PRIVATE),
            date=1640995200,
            text="EMERGENCY: Critical system failure, immediate help needed!",
        )
        assert detector.detect_folder(emergency_message) == MessageFolder.EMERGENCY


@pytest.fixture
def sample_user():
    """Sample Telegram user for testing."""
    return TelegramUser(
        id=123456789, first_name="Test", last_name="User", username="testuser"
    )


@pytest.fixture
def sample_chat():
    """Sample Telegram chat for testing."""
    return TelegramChat(id=-987654321, type=ChatType.GROUP, title="Test Group")


@pytest.fixture
def sample_message(sample_user, sample_chat):
    """Sample Telegram message for testing."""
    return TelegramMessage(
        message_id=12345,
        from_user=sample_user,
        chat=sample_chat,
        date=1640995200,
        text="Test message content",
    )


@pytest.fixture
def sample_update(sample_message):
    """Sample Telegram update for testing."""
    return TelegramUpdate(update_id=98765, message=sample_message)


class TestFixtures:
    """Test the test fixtures themselves."""

    def test_sample_user_fixture(self, sample_user):
        """Verify sample user fixture."""
        assert sample_user.id == 123456789
        assert sample_user.display_name == "@testuser"

    def test_sample_message_fixture(self, sample_message):
        """Verify sample message fixture."""
        assert sample_message.message_text == "Test message content"
        assert sample_message.has_content is True

    def test_sample_update_fixture(self, sample_update):
        """Verify sample update fixture."""
        assert sample_update.effective_message is not None
        assert sample_update.effective_message.message_text == "Test message content"
