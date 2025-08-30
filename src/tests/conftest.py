"""Shared test fixtures and configuration for Telegram bot tests."""

from __future__ import annotations

import json
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from telegram_agent.telegram_models import (
    TelegramBotConfig,
    TelegramUser,
    TelegramChat,
    TelegramMessage,
    TelegramUpdate,
    LLMResponse,
    ChatType,
    MessageFolder,
    ResponseTone,
    Priority,
)


@pytest.fixture(scope="session")
def temp_log_file():
    """Session-scoped temporary log file."""
    with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as f:
        yield Path(f.name)
        Path(f.name).unlink(missing_ok=True)


@pytest.fixture
def test_settings(temp_log_file):
    """Standard test configuration."""
    return TelegramBotConfig(
        telegram_token="123456789:test_token_fixture",
        webhook_base_url="https://test-fixture.example.com",
        log_file=temp_log_file,
        monitored_folders={MessageFolder.ALERTS, MessageFolder.IMPORTANT},
        llm_provider="openai",
        llm_model="gpt-4o-mini",
    )


@pytest.fixture
def sample_user():
    """Standard test user."""
    return TelegramUser(
        id=123456789,
        is_bot=False,
        first_name="TestUser",
        last_name="Fixture",
        username="testuser_fixture",
        language_code="en-US",
    )


@pytest.fixture
def sample_private_chat():
    """Private chat fixture."""
    return TelegramChat(id=987654321, type=ChatType.PRIVATE, first_name="TestUser")


@pytest.fixture
def sample_group_chat():
    """Group chat fixture."""
    return TelegramChat(id=-987654321, type=ChatType.GROUP, title="Test Group Chat")


@pytest.fixture
def alert_group_chat():
    """Alert-specific group chat."""
    return TelegramChat(
        id=-111222333, type=ChatType.SUPERGROUP, title="Production Alerts"
    )


@pytest.fixture
def important_group_chat():
    """Important updates group chat."""
    return TelegramChat(
        id=-444555666, type=ChatType.GROUP, title="Important Team Updates"
    )


@pytest.fixture
def sample_message(sample_user, sample_group_chat):
    """Standard test message."""
    return TelegramMessage(
        message_id=12345,
        from_user=sample_user,
        chat=sample_group_chat,
        date=int(datetime.now().timestamp()),
        text="This is a test message for fixtures",
    )


@pytest.fixture
def alert_message(sample_user, alert_group_chat):
    """Alert message fixture."""
    return TelegramMessage(
        message_id=20001,
        from_user=sample_user,
        chat=alert_group_chat,
        date=int(datetime.now().timestamp()),
        text="ALERT: Service degradation detected on primary database cluster",
    )


@pytest.fixture
def important_message(sample_user, important_group_chat):
    """Important message fixture."""
    return TelegramMessage(
        message_id=30001,
        from_user=sample_user,
        chat=important_group_chat,
        date=int(datetime.now().timestamp()),
        text="Board meeting rescheduled to next Friday at 10 AM",
    )


@pytest.fixture
def casual_message(sample_user, sample_private_chat):
    """Casual message fixture."""
    return TelegramMessage(
        message_id=40001,
        from_user=sample_user,
        chat=sample_private_chat,
        date=int(datetime.now().timestamp()),
        text="Hey, how's your day going?",
    )


@pytest.fixture
def sample_update(sample_message):
    """Standard update fixture."""
    return TelegramUpdate(update_id=98765, message=sample_message)


@pytest.fixture
def alert_update(alert_message):
    """Alert update fixture."""
    return TelegramUpdate(update_id=50001, message=alert_message)


@pytest.fixture
def mock_llm_response_urgent():
    """Mock urgent LLM response."""
    return LLMResponse(
        response="Critical alert acknowledged. Incident response team activated.",
        tone=ResponseTone.URGENT,
        action_required=True,
        priority=Priority.CRITICAL,
        confidence=0.95,
    )


@pytest.fixture
def mock_llm_response_professional():
    """Mock professional LLM response."""
    return LLMResponse(
        response="Important update received. Relevant teams will be notified.",
        tone=ResponseTone.PROFESSIONAL,
        action_required=True,
        priority=Priority.MEDIUM,
        confidence=0.85,
    )


@pytest.fixture
def mock_llm_response_friendly():
    """Mock friendly LLM response."""
    return LLMResponse(
        response="Thanks for the message! I'll help however I can.",
        tone=ResponseTone.FRIENDLY,
        action_required=False,
        priority=Priority.LOW,
        confidence=0.75,
    )


@pytest.fixture
def mock_telegram_bot():
    """Mock Telegram bot instance."""
    bot = AsyncMock()
    bot.set_webhook = AsyncMock()
    bot.send_message = AsyncMock()
    bot.get_me = AsyncMock(return_value={"id": 123, "username": "test_bot"})
    return bot


@pytest.fixture
def webhook_update_data():
    """Standard webhook update data."""
    return {
        "update_id": 123456,
        "message": {
            "message_id": 789,
            "from": {
                "id": 987654321,
                "is_bot": False,
                "first_name": "WebhookTest",
                "username": "webhook_test",
            },
            "chat": {"id": -123456789, "type": "group", "title": "Webhook Test Group"},
            "date": int(datetime.now().timestamp()),
            "text": "Test webhook message processing",
        },
    }


@pytest.fixture
def complex_webhook_data():
    """Complex webhook data with multiple update types."""
    return [
        {
            "update_id": 1,
            "message": {
                "message_id": 101,
                "chat": {"id": 1, "type": "private"},
                "date": int(datetime.now().timestamp()),
                "text": "First message",
            },
        },
        {
            "update_id": 2,
            "edited_message": {
                "message_id": 102,
                "chat": {"id": 1, "type": "private"},
                "date": int(datetime.now().timestamp()),
                "text": "Edited message",
            },
        },
        {
            "update_id": 3,
            "channel_post": {
                "message_id": 103,
                "chat": {"id": -1, "type": "channel", "title": "Test Channel"},
                "date": int(datetime.now().timestamp()),
                "text": "Channel post",
            },
        },
    ]


@pytest.fixture(autouse=True)
def cleanup_temp_files():
    """Automatically cleanup temporary files after tests."""
    yield
    # Cleanup runs after test


class MockAgentsConfig:
    """Mock agents configuration for testing."""

    def __init__(self):
        self.llm = {"provider": "openai", "model": "gpt-4o-mini"}

    def get_llm_config(self):
        return self.llm


@pytest.fixture
def mock_config_manager():
    """Mock config manager for testing."""
    return MockAgentsConfig()


def pytest_configure(config):
    """Configure pytest markers."""
    config.addinivalue_line("markers", "e2e: End-to-end integration tests")
    config.addinivalue_line("markers", "slow: Slow running tests")
    config.addinivalue_line("markers", "integration: Integration tests")


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers automatically."""
    for item in items:
        # Mark e2e tests
        if "e2e" in item.nodeid:
            item.add_marker(pytest.mark.e2e)

        # Mark integration tests
        if "integration" in item.nodeid:
            item.add_marker(pytest.mark.integration)

        # Mark slow tests
        if any(
            keyword in item.name.lower()
            for keyword in ["volume", "performance", "lifecycle"]
        ):
            item.add_marker(pytest.mark.slow)
