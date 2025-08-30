#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "pytest>=7.0.0",
#     "pytest-asyncio>=0.21.0",
#     "httpx>=0.25.0",
#     "fastapi>=0.104.0",
#     "pydantic>=2.5.0",
# ]
# ///

"""End-to-end tests for Telegram bot functionality."""

from __future__ import annotations

import json
import tempfile
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from telegram_agent.telegram_models import (
    TelegramBotConfig,
    TelegramBotService,
    MessageFolder,
    ResponseTone,
    Priority,
)


@pytest.mark.e2e
class TestAlertProcessingE2E:
    """End-to-end alert processing workflow."""

    @patch("telegram_agent.telegram_models.LLMRunner")
    @patch("telegram_agent.telegram_models.Bot")
    @patch("telegram_agent.telegram_models.httpx.AsyncClient")
    @pytest.mark.asyncio
    async def test_critical_alert_workflow(
        self, mock_client, mock_bot, mock_llm_runner, temp_log_file
    ):
        """Test complete critical alert processing."""
        # Setup realistic LLM response
        mock_llm_runner.call_structured.return_value = type(
            "MockResponse",
            (),
            {
                "response": "CRITICAL: Database failure detected. DevOps team alerted immediately.",
                "tone": ResponseTone.URGENT,
                "action_required": True,
                "priority": Priority.CRITICAL,
                "confidence": 0.95,
            },
        )()

        # Setup bot mock
        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance

        settings = TelegramBotConfig(
            telegram_token="123:test",
            webhook_base_url="https://test.com",
            log_file=temp_log_file,
            monitored_folders={MessageFolder.ALERTS, MessageFolder.EMERGENCY},
        )

        service = TelegramBotService(settings)
        service.bot = mock_bot_instance

        # Critical alert scenario
        alert_update = {
            "update_id": 1001,
            "message": {
                "message_id": 5001,
                "from": {
                    "id": 987654321,
                    "is_bot": False,
                    "first_name": "MonitoringBot",
                    "username": "monitoring",
                },
                "chat": {
                    "id": -555666777,
                    "type": "group",
                    "title": "Production Alerts",
                },
                "date": int(datetime.now().timestamp()),
                "text": "CRITICAL: Database connection pool exhausted. Response time >30s. Alert level: EMERGENCY",
            },
        }

        await service.process_update(alert_update)

        # Verify LLM processing
        mock_llm_runner.call_structured.assert_called_once()
        call_args = mock_llm_runner.call_structured.call_args
        assert "CRITICAL" in call_args.kwargs["prompt"]
        assert "Database connection" in call_args.kwargs["prompt"]

        # Verify immediate response
        mock_bot_instance.send_message.assert_called_once()
        response_call = mock_bot_instance.send_message.call_args
        assert response_call.kwargs["chat_id"] == -555666777
        assert "CRITICAL" in response_call.kwargs["text"]
        assert response_call.kwargs["reply_to_message_id"] == 5001

        # Verify comprehensive logging
        log_content = temp_log_file.read_text()
        log_data = json.loads(log_content.strip())

        assert log_data["update_id"] == 1001
        assert log_data["message_id"] == 5001
        assert log_data["chat_type"] == "group"
        assert log_data["folder_detected"] == "alerts"
        assert log_data["auto_response_sent"] is True
        assert "Database connection" in log_data["message_text"]
        assert log_data["processing_time_ms"] > 0


@pytest.mark.e2e
class TestImportantMessageE2E:
    """End-to-end important message workflow."""

    @patch("telegram_agent.telegram_models.LLMRunner")
    @patch("telegram_agent.telegram_models.Bot")
    @patch("telegram_agent.telegram_models.httpx.AsyncClient")
    @pytest.mark.asyncio
    async def test_meeting_update_workflow(
        self, mock_client, mock_bot, mock_llm_runner, temp_log_file
    ):
        """Test important meeting update processing."""
        mock_llm_runner.call_structured.return_value = type(
            "MockResponse",
            (),
            {
                "response": "Meeting update received. Calendar team notified for scheduling adjustment.",
                "tone": ResponseTone.PROFESSIONAL,
                "action_required": True,
                "priority": Priority.MEDIUM,
                "confidence": 0.85,
            },
        )()

        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance

        settings = TelegramBotConfig(
            telegram_token="123:test",
            webhook_base_url="https://test.com",
            log_file=temp_log_file,
            monitored_folders={MessageFolder.IMPORTANT},
        )

        service = TelegramBotService(settings)
        service.bot = mock_bot_instance

        # Important meeting update
        meeting_update = {
            "update_id": 2001,
            "message": {
                "message_id": 6001,
                "from": {
                    "id": 111222333,
                    "is_bot": False,
                    "first_name": "Sarah",
                    "last_name": "Johnson",
                    "username": "sjohnson",
                },
                "chat": {
                    "id": -444555666,
                    "type": "supergroup",
                    "title": "Important Team Updates",
                },
                "date": int(datetime.now().timestamp()),
                "text": "Q4 planning meeting moved from Tuesday to Thursday 2PM. Please update calendars.",
            },
        }

        await service.process_update(meeting_update)

        # Verify professional response
        mock_bot_instance.send_message.assert_called_once()
        response_call = mock_bot_instance.send_message.call_args
        assert "Meeting update received" in response_call.kwargs["text"]
        assert "Calendar team notified" in response_call.kwargs["text"]

        # Verify detailed logging
        log_content = temp_log_file.read_text()
        log_data = json.loads(log_content.strip())

        assert log_data["folder_detected"] == "important"
        assert log_data["user_id"] == 111222333
        assert log_data["chat_title"] == "Important Team Updates"
        assert "Q4 planning meeting" in log_data["message_text"]


@pytest.mark.e2e
class TestNormalMessageE2E:
    """End-to-end normal message workflow."""

    @patch("telegram_agent.telegram_models.Bot")
    @patch("telegram_agent.telegram_models.httpx.AsyncClient")
    @pytest.mark.asyncio
    async def test_casual_conversation_workflow(
        self, mock_client, mock_bot, temp_log_file
    ):
        """Test normal conversation without auto-response."""
        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance

        settings = TelegramBotConfig(
            telegram_token="123:test",
            webhook_base_url="https://test.com",
            log_file=temp_log_file,
            monitored_folders={MessageFolder.ALERTS, MessageFolder.IMPORTANT},
        )

        service = TelegramBotService(settings)
        service.bot = mock_bot_instance

        # Casual conversation message
        casual_update = {
            "update_id": 3001,
            "message": {
                "message_id": 7001,
                "from": {"id": 777888999, "is_bot": False, "first_name": "Mike"},
                "chat": {"id": 777888999, "type": "private"},
                "date": int(datetime.now().timestamp()),
                "text": "Hey, what's the weather like today?",
            },
        }

        await service.process_update(casual_update)

        # Verify NO auto-response
        mock_bot_instance.send_message.assert_not_called()

        # Verify message still logged
        log_content = temp_log_file.read_text()
        log_data = json.loads(log_content.strip())

        assert log_data["message_id"] == 7001
        assert log_data["folder_detected"] is None
        assert log_data["auto_response_sent"] is False
        assert "weather" in log_data["message_text"]


@pytest.mark.e2e
class TestWebhookE2E:
    """End-to-end webhook integration tests."""

    @patch("telegram_agent.telegram_models.LLMRunner")
    @patch("telegram_agent.telegram_bot.bot_service")
    @pytest.mark.asyncio
    async def test_webhook_to_response_flow(self, mock_service, mock_llm_runner):
        """Test complete webhook to response flow."""
        from telegram_bot import app

        # Mock service
        mock_service.process_update = AsyncMock()

        async with AsyncClient(app=app, base_url="http://test") as client:
            webhook_payload = {
                "update_id": 4001,
                "message": {
                    "message_id": 8001,
                    "from": {"id": 123456, "is_bot": False, "first_name": "AlertBot"},
                    "chat": {
                        "id": -999000111,
                        "type": "group",
                        "title": "System Monitoring",
                    },
                    "date": int(datetime.now().timestamp()),
                    "text": "Service health check failed - investigating",
                },
            }

            response = await client.post("/webhook", json=webhook_payload)

            assert response.status_code == 200
            assert response.json() == {"status": "ok"}
            mock_service.process_update.assert_called_once_with(webhook_payload)


@pytest.mark.e2e
class TestMultiFolderE2E:
    """End-to-end tests with multiple folder categories."""

    @patch("telegram_agent.telegram_models.LLMRunner")
    @patch("telegram_agent.telegram_models.Bot")
    @patch("telegram_agent.telegram_models.httpx.AsyncClient")
    @pytest.mark.asyncio
    async def test_folder_priority_handling(
        self, mock_client, mock_bot, mock_llm_runner, temp_log_file
    ):
        """Test handling of multiple folder types with different priorities."""

        # Different LLM responses for different folders
        def mock_llm_response(provider, model, prompt, response_model):
            if "emergency" in prompt.lower():
                return type(
                    "EmergencyResponse",
                    (),
                    {
                        "response": "EMERGENCY PROTOCOL ACTIVATED. Incident response team dispatched.",
                        "tone": ResponseTone.URGENT,
                        "action_required": True,
                        "priority": Priority.CRITICAL,
                    },
                )()
            else:
                return type(
                    "StandardResponse",
                    (),
                    {
                        "response": "Message logged and will be processed shortly.",
                        "tone": ResponseTone.PROFESSIONAL,
                        "action_required": False,
                        "priority": Priority.MEDIUM,
                    },
                )()

        mock_llm_runner.call_structured.side_effect = mock_llm_response
        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance

        settings = TelegramBotConfig(
            telegram_token="123:test",
            webhook_base_url="https://test.com",
            log_file=temp_log_file,
            monitored_folders={MessageFolder.IMPORTANT, MessageFolder.EMERGENCY},
        )

        service = TelegramBotService(settings)
        service.bot = mock_bot_instance

        # Test sequence: important then emergency
        messages = [
            {
                "update_id": 5001,
                "message": {
                    "message_id": 9001,
                    "chat": {
                        "id": -111222,
                        "type": "group",
                        "title": "Important Updates",
                    },
                    "date": int(datetime.now().timestamp()),
                    "text": "New policy update effective Monday",
                },
            },
            {
                "update_id": 5002,
                "message": {
                    "message_id": 9002,
                    "chat": {
                        "id": -333444,
                        "type": "group",
                        "title": "Emergency Response",
                    },
                    "date": int(datetime.now().timestamp()),
                    "text": "EMERGENCY: Building evacuation required due to gas leak",
                },
            },
        ]

        # Process both messages
        for update in messages:
            await service.process_update(update)

        # Verify both responses sent
        assert mock_bot_instance.send_message.call_count == 2

        # Verify different response tones
        calls = mock_bot_instance.send_message.call_args_list
        first_response = calls[0].kwargs["text"]
        second_response = calls[1].kwargs["text"]

        assert "processed shortly" in first_response
        assert "EMERGENCY PROTOCOL" in second_response

        # Verify comprehensive logging
        log_content = temp_log_file.read_text()
        log_lines = log_content.strip().split("\n")
        assert len(log_lines) == 2

        # Parse both log entries
        important_log = json.loads(log_lines[0])
        emergency_log = json.loads(log_lines[1])

        assert important_log["folder_detected"] == "important"
        assert emergency_log["folder_detected"] == "emergency"
        assert emergency_log["message_text"].startswith("EMERGENCY:")


@pytest.mark.e2e
class TestBotLifecycleE2E:
    """Test complete bot lifecycle."""

    @patch("telegram_agent.telegram_models.LLMRunner")
    @patch("telegram_agent.telegram_models.Bot")
    @patch("telegram_agent.telegram_models.httpx.AsyncClient")
    @pytest.mark.asyncio
    async def test_startup_shutdown_cycle(
        self, mock_client, mock_bot, mock_llm_runner, temp_log_file
    ):
        """Test bot startup, processing, and shutdown."""
        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance
        mock_client_instance = AsyncMock()
        mock_client.return_value = mock_client_instance

        settings = TelegramBotConfig(
            telegram_token="123:lifecycle_test",
            webhook_base_url="https://lifecycle-test.com",
            log_file=temp_log_file,
        )

        # Startup
        service = TelegramBotService(settings)
        service.bot = mock_bot_instance
        service.http_client = mock_client_instance

        await service.setup_webhook()
        mock_bot_instance.set_webhook.assert_called_once()

        # Process a message
        test_update = {
            "update_id": 6001,
            "message": {
                "message_id": 10001,
                "chat": {"id": 12345, "type": "private"},
                "date": int(datetime.now().timestamp()),
                "text": "Test lifecycle message",
            },
        }

        await service.process_update(test_update)

        # Verify logging occurred
        assert temp_log_file.exists()
        log_content = temp_log_file.read_text()
        assert "Test lifecycle message" in log_content

        # Shutdown
        await service.shutdown()
        mock_client_instance.aclose.assert_called_once()


@pytest.mark.e2e
class TestRealWorldScenariosE2E:
    """Real-world scenario end-to-end tests."""

    @patch("telegram_agent.telegram_models.LLMRunner")
    @patch("telegram_agent.telegram_models.Bot")
    @patch("telegram_agent.telegram_models.httpx.AsyncClient")
    @pytest.mark.asyncio
    async def test_production_incident_scenario(
        self, mock_client, mock_bot, mock_llm_runner, temp_log_file
    ):
        """Test realistic production incident handling."""

        # Incident sequence responses
        responses = [
            {
                "response": "Initial incident report logged. Engineering team notified.",
                "tone": ResponseTone.URGENT,
                "action_required": True,
                "priority": Priority.HIGH,
            },
            {
                "response": "Incident escalated to critical. War room activated.",
                "tone": ResponseTone.URGENT,
                "action_required": True,
                "priority": Priority.CRITICAL,
            },
            {
                "response": "Resolution update received. Monitoring for stability.",
                "tone": ResponseTone.PROFESSIONAL,
                "action_required": True,
                "priority": Priority.MEDIUM,
            },
        ]

        response_iter = iter(responses)
        mock_llm_runner.call_structured.side_effect = lambda *a, **k: type(
            "Response", (), next(response_iter)
        )()

        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance

        settings = TelegramBotConfig(
            telegram_token="123:incident_test",
            webhook_base_url="https://incident-test.com",
            log_file=temp_log_file,
            monitored_folders={MessageFolder.ALERTS, MessageFolder.EMERGENCY},
        )

        service = TelegramBotService(settings)
        service.bot = mock_bot_instance

        # Incident timeline
        incidents = [
            {
                "update_id": 7001,
                "message": {
                    "message_id": 11001,
                    "from": {"id": 1001, "is_bot": False, "first_name": "AlertSystem"},
                    "chat": {
                        "id": -700800,
                        "type": "group",
                        "title": "Production Alerts",
                    },
                    "date": int(datetime.now().timestamp()),
                    "text": "Service latency spike detected: 95th percentile >2s",
                },
            },
            {
                "update_id": 7002,
                "message": {
                    "message_id": 11002,
                    "from": {"id": 1001, "is_bot": False, "first_name": "AlertSystem"},
                    "chat": {
                        "id": -700800,
                        "type": "group",
                        "title": "Production Alerts",
                    },
                    "date": int(datetime.now().timestamp()),
                    "text": "CRITICAL: Multiple service failures. Customer impact confirmed.",
                },
            },
            {
                "update_id": 7003,
                "message": {
                    "message_id": 11003,
                    "from": {"id": 2001, "is_bot": False, "first_name": "Engineer"},
                    "chat": {
                        "id": -700800,
                        "type": "group",
                        "title": "Production Alerts",
                    },
                    "date": int(datetime.now().timestamp()),
                    "text": "Fix deployed. Metrics returning to normal. Monitoring for 30 minutes.",
                },
            },
        ]

        # Process incident sequence
        for incident in incidents:
            await service.process_update(incident)

        # Verify all responses sent
        assert mock_bot_instance.send_message.call_count == 3

        # Verify escalating response urgency
        calls = mock_bot_instance.send_message.call_args_list
        first_text = calls[0].kwargs["text"]
        second_text = calls[1].kwargs["text"]
        third_text = calls[2].kwargs["text"]

        assert "Initial incident" in first_text
        assert "War room activated" in second_text
        assert "Resolution update" in third_text

        # Verify complete incident log
        log_content = temp_log_file.read_text()
        log_lines = [json.loads(line) for line in log_content.strip().split("\n")]

        assert len(log_lines) == 3
        assert all(log["folder_detected"] == "alerts" for log in log_lines)
        assert all(log["auto_response_sent"] for log in log_lines)

        # Verify timeline
        timestamps = [log["update_id"] for log in log_lines]
        assert timestamps == [7001, 7002, 7003]


@pytest.mark.e2e
class TestPerformanceE2E:
    """End-to-end performance and reliability tests."""

    @patch("telegram_agent.telegram_models.LLMRunner")
    @patch("telegram_agent.telegram_models.Bot")
    @patch("telegram_agent.telegram_models.httpx.AsyncClient")
    @pytest.mark.asyncio
    async def test_high_volume_processing(
        self, mock_client, mock_bot, mock_llm_runner, temp_log_file
    ):
        """Test processing multiple messages quickly."""
        mock_llm_runner.call_structured.return_value = type(
            "Response",
            (),
            {
                "response": "Bulk message processed",
                "tone": ResponseTone.PROFESSIONAL,
                "action_required": False,
                "priority": Priority.LOW,
            },
        )()

        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance

        settings = TelegramBotConfig(
            telegram_token="123:volume_test",
            webhook_base_url="https://volume-test.com",
            log_file=temp_log_file,
            monitored_folders={MessageFolder.IMPORTANT},
        )

        service = TelegramBotService(settings)
        service.bot = mock_bot_instance

        # Generate multiple messages
        updates = []
        for i in range(10):
            updates.append(
                {
                    "update_id": 8000 + i,
                    "message": {
                        "message_id": 12000 + i,
                        "chat": {
                            "id": -800900,
                            "type": "group",
                            "title": "Important Notifications",
                        },
                        "date": int(datetime.now().timestamp()) + i,
                        "text": f"Important update #{i + 1}: Status report received",
                    },
                }
            )

        # Process all updates
        start_time = datetime.now()
        for update in updates:
            await service.process_update(update)
        processing_time = (datetime.now() - start_time).total_seconds()

        # Verify performance
        assert processing_time < 5.0  # Should complete within 5 seconds
        assert mock_bot_instance.send_message.call_count == 10

        # Verify all logged
        log_content = temp_log_file.read_text()
        log_lines = log_content.strip().split("\n")
        assert len(log_lines) == 10

        # Verify processing times recorded
        for i, line in enumerate(log_lines):
            log_data = json.loads(line)
            assert log_data["message_id"] == 12000 + i
            assert log_data["processing_time_ms"] >= 0


@pytest.fixture
def temp_log_file():
    """Temporary log file for testing."""
    with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as f:
        yield Path(f.name)
        Path(f.name).unlink(missing_ok=True)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
