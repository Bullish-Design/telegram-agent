#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "pytest>=7.0.0",
#     "pytest-asyncio>=0.21.0",
#     "pytest-mock>=3.10.0",
#     "pydantic>=2.5.0",
# ]
# ///

"""Test suite for Telegram bot services."""

from __future__ import annotations

import json
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from telegram_agent.telegram_models import (
    TelegramBotConfig,
    TelegramBotService,
    MessageLogger,
    LLMResponseGenerator,
    FolderDetector,
    TelegramMessage,
    TelegramChat,
    TelegramUser,
    MessageLogEntry,
    LLMResponse,
    ChatType,
    MessageFolder,
    ResponseTone,
    Priority,
)


class TestMessageLogger:
    """Test message logging service."""

    @pytest.fixture
    def temp_log_file(self):
        """Create temporary log file."""
        with tempfile.NamedTemporaryFile(mode="w", suffix=".jsonl", delete=False) as f:
            yield Path(f.name)
            Path(f.name).unlink(missing_ok=True)

    @pytest.mark.asyncio
    async def test_log_message_creation(self, temp_log_file):
        """Test message logging to file."""
        logger = MessageLogger(log_file=temp_log_file)

        entry = MessageLogEntry(
            update_id=1,
            message_id=123,
            chat_id=456,
            chat_type=ChatType.PRIVATE,
            message_text="Test message",
        )

        await logger.log_message(entry)

        # Verify file content
        content = temp_log_file.read_text()
        logged_data = json.loads(content.strip())

        assert logged_data["message_id"] == 123
        assert logged_data["message_text"] == "Test message"
        assert "timestamp" in logged_data

    @pytest.mark.asyncio
    async def test_log_directory_creation(self):
        """Test automatic directory creation."""
        with tempfile.TemporaryDirectory() as tmpdir:
            log_path = Path(tmpdir) / "nested" / "dir" / "test.jsonl"
            logger = MessageLogger(log_file=log_path)

            entry = MessageLogEntry(
                update_id=1, message_id=123, chat_id=456, chat_type=ChatType.PRIVATE
            )

            await logger.log_message(entry)
            assert log_path.exists()


class TestLLMResponseGenerator:
    """Test LLM response generation."""

    @pytest.fixture
    def mock_llm_runner(self):
        """Mock LLM runner."""
        with patch("telegram_agent.telegram_models.LLMRunner") as mock:
            yield mock

    @pytest.mark.asyncio
    async def test_generate_response_success(self, mock_llm_runner, sample_message):
        """Test successful LLM response generation."""
        # Mock successful LLM response
        mock_response = LLMResponse(
            response="Alert acknowledged and logged",
            tone=ResponseTone.URGENT,
            action_required=True,
            priority=Priority.HIGH,
        )
        mock_llm_runner.call_structured.return_value = mock_response

        generator = LLMResponseGenerator(provider="openai", model="gpt-4o-mini")

        result = await generator.generate_response(sample_message, MessageFolder.ALERTS)

        assert result == mock_response
        assert result.tone == ResponseTone.URGENT
        mock_llm_runner.call_structured.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_response_failure(self, mock_llm_runner, sample_message):
        """Test LLM response generation failure."""
        mock_llm_runner.call_structured.side_effect = Exception("API Error")

        generator = LLMResponseGenerator(provider="openai", model="gpt-4o-mini")

        result = await generator.generate_response(sample_message)
        assert result is None

    def test_context_prompt_building(self, sample_message):
        """Test context prompt construction."""
        generator = LLMResponseGenerator(provider="openai", model="gpt-4o-mini")

        context = generator._build_context_prompt(sample_message, MessageFolder.ALERTS)

        assert "alerts" in context.lower()
        assert sample_message.message_text in context
        assert "JSON" in context


class TestTelegramBotService:
    """Test main bot service."""

    @pytest.fixture
    def mock_settings(self, temp_log_file):
        """Create mock settings."""
        return TelegramBotConfig(
            telegram_token="123456789:test_token",
            webhook_base_url="https://test.example.com",
            log_file=temp_log_file,
        )

    @pytest.fixture
    def temp_log_file(self):
        """Temporary log file."""
        with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as f:
            yield Path(f.name)
            Path(f.name).unlink(missing_ok=True)

    @patch("telegram_agent.telegram_models.Bot")
    @patch("telegram_agent.telegram_models.httpx.AsyncClient")
    def test_service_initialization(self, mock_client, mock_bot, mock_settings):
        """Test service initialization."""
        service = TelegramBotService(mock_settings)

        assert service.settings == mock_settings
        assert isinstance(service.folder_detector, FolderDetector)
        assert isinstance(service.llm_generator, LLMResponseGenerator)
        assert isinstance(service.message_logger, MessageLogger)

    @patch("telegram_agent.telegram_models.Bot")
    @patch("telegram_agent.telegram_models.httpx.AsyncClient")
    @pytest.mark.asyncio
    async def test_webhook_setup(self, mock_client, mock_bot, mock_settings):
        """Test webhook configuration."""
        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance

        service = TelegramBotService(mock_settings)
        service.bot = mock_bot_instance

        await service.setup_webhook()

        mock_bot_instance.set_webhook.assert_called_once_with(
            url="https://test.example.com/webhook"
        )

    @patch("telegram_agent.telegram_models.Bot")
    @patch("telegram_agent.telegram_models.httpx.AsyncClient")
    @patch("telegram_agent.telegram_models.LLMRunner")
    @pytest.mark.asyncio
    async def test_message_processing_with_response(
        self, mock_llm_runner, mock_client, mock_bot, mock_settings, sample_update
    ):
        """Test message processing with LLM response."""
        # Setup mocks
        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance

        mock_llm_response = LLMResponse(
            response="Alert processed successfully",
            tone=ResponseTone.URGENT,
            action_required=True,
            priority=Priority.HIGH,
        )
        mock_llm_runner.call_structured.return_value = mock_llm_response

        # Create service
        service = TelegramBotService(mock_settings)
        service.bot = mock_bot_instance

        # Add alert keyword to trigger response
        sample_update.message.text = "Server alert: system down"

        await service.process_update(sample_update.model_dump())

        # Verify bot response was sent
        mock_bot_instance.send_message.assert_called_once()
        call_args = mock_bot_instance.send_message.call_args
        assert call_args.kwargs["text"] == "Alert processed successfully"
        assert call_args.kwargs["chat_id"] == sample_update.message.chat.id

    @patch("telegram_agent.telegram_models.Bot")
    @patch("telegram_agent.telegram_models.httpx.AsyncClient")
    @pytest.mark.asyncio
    async def test_message_processing_no_response(
        self, mock_client, mock_bot, mock_settings, sample_update
    ):
        """Test message processing without auto-response."""
        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance

        service = TelegramBotService(mock_settings)
        service.bot = mock_bot_instance

        # Regular message (no special keywords)
        sample_update.message.text = "How's everyone doing?"

        await service.process_update(sample_update.model_dump())

        # Verify no response was sent
        mock_bot_instance.send_message.assert_not_called()


@pytest.mark.asyncio
class TestServiceIntegration:
    """Integration tests for service components."""

    @patch("telegram_agent.telegram_models.LLMRunner")
    async def test_full_message_pipeline(self, mock_llm_runner, temp_log_file):
        """Test complete message processing pipeline."""
        # Setup
        settings = TelegramBotConfig(
            telegram_token="123:test",
            webhook_base_url="https://test.com",
            log_file=temp_log_file,
        )

        mock_llm_response = LLMResponse(
            response="Important message logged",
            tone=ResponseTone.PROFESSIONAL,
            action_required=True,
            priority=Priority.MEDIUM,
        )
        mock_llm_runner.call_structured.return_value = mock_llm_response

        # Create components
        detector = FolderDetector(monitored_folders={MessageFolder.IMPORTANT})
        generator = LLMResponseGenerator(provider="openai", model="gpt-4o-mini")
        logger = MessageLogger(log_file=temp_log_file)

        # Test message
        message = TelegramMessage(
            message_id=1,
            chat=TelegramChat(
                id=123, type=ChatType.GROUP, title="Important Team Updates"
            ),
            date=int(datetime.now().timestamp()),
            text="Budget review scheduled for Friday",
        )

        # Process pipeline
        folder = detector.detect_folder(message)
        assert folder == MessageFolder.IMPORTANT

        llm_response = await generator.generate_response(message, folder)
        assert llm_response.response == "Important message logged"

        log_entry = MessageLogEntry(
            update_id=1,
            message_id=message.message_id,
            chat_id=message.chat.id,
            chat_type=message.chat.type,
            message_text=message.message_text,
            folder_detected=folder,
            llm_response=llm_response.response,
            auto_response_sent=True,
        )

        await logger.log_message(log_entry)

        # Verify logging
        content = temp_log_file.read_text()
        logged_data = json.loads(content.strip())
        assert logged_data["folder_detected"] == "important"
        assert logged_data["auto_response_sent"] is True


@pytest.fixture
def temp_log_file():
    """Temporary log file fixture."""
    with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as f:
        yield Path(f.name)
        Path(f.name).unlink(missing_ok=True)


@pytest.fixture
def sample_user():
    """Sample user fixture."""
    return TelegramUser(
        id=123456789, first_name="Test", last_name="User", username="testuser"
    )


@pytest.fixture
def sample_chat():
    """Sample chat fixture."""
    return TelegramChat(id=-987654321, type=ChatType.GROUP, title="Test Group")


@pytest.fixture
def sample_message(sample_user, sample_chat):
    """Sample message fixture."""
    return TelegramMessage(
        message_id=12345,
        from_user=sample_user,
        chat=sample_chat,
        date=1640995200,
        text="Test message content",
    )


@pytest.fixture
def sample_update(sample_message):
    """Sample update fixture."""
    return TelegramUpdate(update_id=98765, message=sample_message)
