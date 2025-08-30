"""Test utilities and helpers for Telegram bot testing."""

from __future__ import annotations

import json
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
from unittest.mock import AsyncMock

from telegram_agent.telegram_models import (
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


class TelegramTestDataFactory:
    """Factory for creating test data objects."""

    @staticmethod
    def create_user(
        user_id: int = 123456789,
        first_name: str = "TestUser",
        username: str = "testuser",
        **kwargs,
    ) -> TelegramUser:
        """Create test user with defaults."""
        return TelegramUser(
            id=user_id, first_name=first_name, username=username, **kwargs
        )

    @staticmethod
    def create_private_chat(chat_id: int = 987654321, **kwargs) -> TelegramChat:
        """Create private chat for testing."""
        return TelegramChat(id=chat_id, type=ChatType.PRIVATE, **kwargs)

    @staticmethod
    def create_group_chat(
        chat_id: int = -987654321, title: str = "Test Group", **kwargs
    ) -> TelegramChat:
        """Create group chat for testing."""
        return TelegramChat(id=chat_id, type=ChatType.GROUP, title=title, **kwargs)

    @staticmethod
    def create_message(
        message_id: int = 12345,
        text: str = "Test message",
        chat: TelegramChat | None = None,
        user: TelegramUser | None = None,
        **kwargs,
    ) -> TelegramMessage:
        """Create test message with defaults."""
        if chat is None:
            chat = TelegramTestDataFactory.create_private_chat()
        if user is None:
            user = TelegramTestDataFactory.create_user()

        return TelegramMessage(
            message_id=message_id,
            from_user=user,
            chat=chat,
            date=int(datetime.now().timestamp()),
            text=text,
            **kwargs,
        )

    @staticmethod
    def create_update(
        update_id: int = 98765, message: TelegramMessage | None = None, **kwargs
    ) -> TelegramUpdate:
        """Create test update with defaults."""
        if message is None:
            message = TelegramTestDataFactory.create_message()

        return TelegramUpdate(update_id=update_id, message=message, **kwargs)

    @staticmethod
    def create_alert_scenario() -> TelegramUpdate:
        """Create realistic alert scenario."""
        user = TelegramTestDataFactory.create_user(
            user_id=999888777, first_name="MonitoringSystem", username="alerts_bot"
        )

        chat = TelegramTestDataFactory.create_group_chat(
            chat_id=-123456789, title="Production Alerts"
        )

        message = TelegramTestDataFactory.create_message(
            message_id=50001,
            text="CRITICAL: API response time >5s, error rate 15%, investigating",
            chat=chat,
            user=user,
        )

        return TelegramTestDataFactory.create_update(update_id=70001, message=message)

    @staticmethod
    def create_important_scenario() -> TelegramUpdate:
        """Create realistic important message scenario."""
        user = TelegramTestDataFactory.create_user(
            user_id=555444333, first_name="TeamLead", username="team_lead"
        )

        chat = TelegramTestDataFactory.create_group_chat(
            chat_id=-987654321, title="Important Company Updates"
        )

        message = TelegramTestDataFactory.create_message(
            message_id=60001,
            text="All-hands meeting tomorrow 10AM. Budget review and Q1 planning.",
            chat=chat,
            user=user,
        )

        return TelegramTestDataFactory.create_update(update_id=80001, message=message)


class MockTelegramBot:
    """Enhanced mock Telegram bot for testing."""

    def __init__(self):
        self.mock = AsyncMock()
        self.sent_messages: List[Dict[str, Any]] = []
        self.webhook_set = False

        # Track method calls
        self.mock.send_message.side_effect = self._track_send_message
        self.mock.set_webhook.side_effect = self._track_set_webhook

    async def _track_send_message(self, **kwargs):
        """Track sent messages for verification."""
        self.sent_messages.append(kwargs)
        return {"message_id": len(self.sent_messages) + 1000}

    async def _track_set_webhook(self, **kwargs):
        """Track webhook setup."""
        self.webhook_set = True
        return True

    def get_last_message(self) -> Dict[str, Any] | None:
        """Get the last sent message."""
        return self.sent_messages[-1] if self.sent_messages else None

    def get_messages_for_chat(self, chat_id: int) -> List[Dict[str, Any]]:
        """Get all messages sent to specific chat."""
        return [msg for msg in self.sent_messages if msg.get("chat_id") == chat_id]

    def clear_history(self):
        """Clear message history."""
        self.sent_messages.clear()
        self.webhook_set = False


class LogFileAnalyzer:
    """Utility for analyzing test log files."""

    def __init__(self, log_file: Path):
        self.log_file = log_file

    def get_all_entries(self) -> List[Dict[str, Any]]:
        """Get all log entries."""
        if not self.log_file.exists():
            return []

        entries = []
        with open(self.log_file) as f:
            for line in f:
                if line.strip():
                    entries.append(json.loads(line))
        return entries

    def get_entries_by_folder(self, folder: str) -> List[Dict[str, Any]]:
        """Get entries for specific folder."""
        return [
            entry
            for entry in self.get_all_entries()
            if entry.get("folder_detected") == folder
        ]

    def get_entries_with_responses(self) -> List[Dict[str, Any]]:
        """Get entries that triggered auto-responses."""
        return [
            entry
            for entry in self.get_all_entries()
            if entry.get("auto_response_sent", False)
        ]

    def get_performance_stats(self) -> Dict[str, Any]:
        """Get performance statistics from logs."""
        entries = self.get_all_entries()
        if not entries:
            return {}

        processing_times = [
            entry.get("processing_time_ms", 0)
            for entry in entries
            if "processing_time_ms" in entry
        ]

        return {
            "total_messages": len(entries),
            "avg_processing_ms": sum(processing_times) / len(processing_times)
            if processing_times
            else 0,
            "max_processing_ms": max(processing_times) if processing_times else 0,
            "min_processing_ms": min(processing_times) if processing_times else 0,
            "responses_sent": len(self.get_entries_with_responses()),
        }


class WebhookTestClient:
    """Helper for testing webhook endpoints."""

    @staticmethod
    def create_webhook_payload(
        update_id: int,
        message_id: int,
        chat_id: int,
        text: str,
        chat_type: str = "private",
        chat_title: str | None = None,
        user_id: int = 123456789,
        user_name: str = "TestUser",
    ) -> Dict[str, Any]:
        """Create webhook payload for testing."""
        payload = {
            "update_id": update_id,
            "message": {
                "message_id": message_id,
                "from": {"id": user_id, "is_bot": False, "first_name": user_name},
                "chat": {"id": chat_id, "type": chat_type},
                "date": int(datetime.now().timestamp()),
                "text": text,
            },
        }

        if chat_title:
            payload["message"]["chat"]["title"] = chat_title

        return payload


class AssertionHelpers:
    """Custom assertion helpers for Telegram bot testing."""

    @staticmethod
    def assert_log_entry_valid(log_entry: Dict[str, Any]):
        """Assert log entry has required fields."""
        required_fields = [
            "timestamp",
            "update_id",
            "message_id",
            "chat_id",
            "chat_type",
            "auto_response_sent",
        ]

        for field in required_fields:
            assert field in log_entry, f"Missing required field: {field}"

        # Validate timestamp format
        timestamp = log_entry["timestamp"]
        datetime.fromisoformat(timestamp.replace("Z", "+00:00"))

    @staticmethod
    def assert_bot_response_valid(response_kwargs: Dict[str, Any]):
        """Assert bot response has required parameters."""
        assert "chat_id" in response_kwargs
        assert "text" in response_kwargs
        assert len(response_kwargs["text"]) <= 200
        assert len(response_kwargs["text"]) > 0

    @staticmethod
    def assert_folder_detection_accurate(
        message_text: str, chat_title: str, expected_folder: MessageFolder | None
    ):
        """Assert folder detection matches expectations."""
        from telegram_agent.telegram_models import FolderDetector

        detector = FolderDetector(
            monitored_folders={
                MessageFolder.ALERTS,
                MessageFolder.IMPORTANT,
                MessageFolder.EMERGENCY,
            }
        )

        message = TelegramTestDataFactory.create_message(
            text=message_text,
            chat=TelegramTestDataFactory.create_group_chat(title=chat_title),
        )

        detected = detector.detect_folder(message)
        assert detected == expected_folder, (
            f"Expected {expected_folder}, got {detected}"
        )


# Test data constants
TEST_SCENARIOS = {
    "critical_alert": {
        "text": "CRITICAL: Database cluster failure, all services affected",
        "expected_folder": MessageFolder.EMERGENCY,
        "expected_tone": ResponseTone.URGENT,
        "expected_priority": Priority.CRITICAL,
    },
    "service_warning": {
        "text": "Warning: High memory usage on web servers (85%)",
        "expected_folder": MessageFolder.ALERTS,
        "expected_tone": ResponseTone.URGENT,
        "expected_priority": Priority.HIGH,
    },
    "meeting_update": {
        "text": "Board meeting rescheduled to Friday 2PM",
        "expected_folder": MessageFolder.IMPORTANT,
        "expected_tone": ResponseTone.PROFESSIONAL,
        "expected_priority": Priority.MEDIUM,
    },
    "casual_chat": {
        "text": "Anyone know good lunch spots nearby?",
        "expected_folder": None,
        "expected_tone": ResponseTone.FRIENDLY,
        "expected_priority": Priority.LOW,
    },
}


class TestEnvironmentManager:
    """Manages test environment setup and cleanup."""

    def __init__(self):
        self.temp_files: List[Path] = []
        self.temp_dirs: List[Path] = []

    def create_temp_log_file(self) -> Path:
        """Create temporary log file."""
        with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as f:
            temp_path = Path(f.name)
            self.temp_files.append(temp_path)
            return temp_path

    def create_temp_config_dir(self) -> Path:
        """Create temporary config directory."""
        temp_dir = Path(tempfile.mkdtemp(prefix="telegram_bot_test_"))
        self.temp_dirs.append(temp_dir)
        return temp_dir

    def cleanup(self):
        """Clean up all temporary resources."""
        for file_path in self.temp_files:
            file_path.unlink(missing_ok=True)

        for dir_path in self.temp_dirs:
            if dir_path.exists():
                import shutil

                shutil.rmtree(dir_path)

        self.temp_files.clear()
        self.temp_dirs.clear()
