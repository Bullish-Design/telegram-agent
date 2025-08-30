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

"""Integration tests for Telegram bot components."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient
from httpx import AsyncClient

from telegram_agent.telegram_models import (
    TelegramBotConfig,
    TelegramBotService,
    ChatType,
    MessageFolder,
)


@pytest.fixture
def test_settings():
    """Test configuration."""
    with tempfile.NamedTemporaryFile(suffix=".jsonl", delete=False) as f:
        log_path = Path(f.name)
        yield TelegramBotConfig(
            telegram_token="123456789:test_token_for_integration",
            webhook_base_url="https://test-integration.example.com",
            log_file=log_path,
            monitored_folders={MessageFolder.ALERTS, MessageFolder.IMPORTANT},
        )
        log_path.unlink(missing_ok=True)


@pytest.fixture
def mock_bot_service():
    """Mock bot service for testing."""
    with patch("telegram_bot.bot_service") as mock:
        service = AsyncMock()
        service.process_update = AsyncMock()
        service.setup_webhook = AsyncMock()
        service.shutdown = AsyncMock()
        mock.return_value = service
        yield service


class TestFastAPIIntegration:
    """Test FastAPI webhook integration."""

    def test_app_creation(self):
        """Test FastAPI app can be created."""
        # Import here to avoid issues with global state
        from telegram_bot import app

        assert app.title == "Telegram Bot with Agents"

    @pytest.mark.asyncio
    async def test_webhook_endpoint(self, mock_bot_service):
        """Test webhook endpoint processing."""
        from telegram_bot import app

        # Mock global service
        with patch("telegram_bot.bot_service", mock_bot_service):
            async with AsyncClient(app=app, base_url="http://test") as client:
                webhook_data = {
                    "update_id": 12345,
                    "message": {
                        "message_id": 1,
                        "chat": {"id": 123, "type": "private"},
                        "date": 1640995200,
                        "text": "Test webhook message",
                    },
                }

                response = await client.post("/webhook", json=webhook_data)

                assert response.status_code == 200
                assert response.json() == {"status": "ok"}
                mock_bot_service.process_update.assert_called_once_with(webhook_data)

    @pytest.mark.asyncio
    async def test_health_endpoint(self):
        """Test health check endpoint."""
        from telegram_bot import app

        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.get("/health")

            assert response.status_code == 200
            assert response.json() == {"status": "healthy"}

    @pytest.mark.asyncio
    async def test_webhook_error_handling(self, mock_bot_service):
        """Test webhook error handling."""
        from telegram_bot import app

        # Mock service to raise exception
        mock_bot_service.process_update.side_effect = Exception("Processing error")

        with patch("telegram_bot.bot_service", mock_bot_service):
            async with AsyncClient(app=app, base_url="http://test") as client:
                response = await client.post("/webhook", json={"invalid": "data"})

                assert response.status_code == 200
                result = response.json()
                assert result["status"] == "error"
                assert "message" in result


class TestBotServiceIntegration:
    """Test bot service component integration."""

    @patch("telegram_models.Bot")
    @patch("telegram_models.httpx.AsyncClient")
    @patch("telegram_models.LLMRunner")
    @pytest.mark.asyncio
    async def test_complete_message_flow(
        self, mock_llm_runner, mock_client, mock_bot, test_settings
    ):
        """Test complete message processing flow."""
        # Setup mocks
        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance

        mock_llm_runner.call_structured.return_value = {
            "response": "Alert acknowledged",
            "tone": "urgent",
            "action_required": True,
            "priority": "high",
            "confidence": 0.9,
        }

        # Create service
        service = TelegramBotService(test_settings)
        service.bot = mock_bot_instance

        # Test update with alert
        update_data = {
            "update_id": 1,
            "message": {
                "message_id": 123,
                "from": {"id": 456, "is_bot": False, "first_name": "TestUser"},
                "chat": {"id": -789, "type": "group", "title": "System Alerts"},
                "date": 1640995200,
                "text": "Database connection failed - immediate attention required",
            },
        }

        await service.process_update(update_data)

        # Verify LLM was called
        mock_llm_runner.call_structured.assert_called_once()

        # Verify bot response
        mock_bot_instance.send_message.assert_called_once()

        # Verify log file
        log_content = test_settings.log_file.read_text()
        log_data = json.loads(log_content.strip())

        assert log_data["message_id"] == 123
        assert log_data["folder_detected"] == "alerts"
        assert log_data["auto_response_sent"] is True

    @patch("telegram_models.Bot")
    @patch("telegram_models.httpx.AsyncClient")
    @pytest.mark.asyncio
    async def test_service_lifecycle(self, mock_client, mock_bot, test_settings):
        """Test service setup and shutdown."""
        mock_bot_instance = AsyncMock()
        mock_bot.return_value = mock_bot_instance
        mock_client_instance = AsyncMock()
        mock_client.return_value = mock_client_instance

        service = TelegramBotService(test_settings)
        service.bot = mock_bot_instance
        service.http_client = mock_client_instance

        # Test setup
        await service.setup_webhook()
        mock_bot_instance.set_webhook.assert_called_once()

        # Test shutdown
        await service.shutdown()
        mock_client_instance.aclose.assert_called_once()


class TestConfigurationIntegration:
    """Test configuration loading and validation."""

    def test_settings_from_environment(self, monkeypatch):
        """Test settings loading from environment variables."""
        monkeypatch.setenv("TELEGRAM_TOKEN", "123:env_token")
        monkeypatch.setenv("WEBHOOK_BASE_URL", "https://env.example.com")
        monkeypatch.setenv("LLM_PROVIDER", "anthropic")
        monkeypatch.setenv("LLM_MODEL", "claude-3-sonnet")

        settings = TelegramBotConfig()

        assert settings.telegram_token == "123:env_token"
        assert settings.webhook_base_url == "https://env.example.com"
        assert settings.llm_provider == "anthropic"
        assert settings.llm_model == "claude-3-sonnet"

    def test_settings_validation_integration(self):
        """Test comprehensive settings validation."""
        # Should raise validation error for invalid webhook
        with pytest.raises(Exception):
            TelegramBotConfig(
                telegram_token="123:token", webhook_base_url="http://insecure.com"
            )

        # Should raise for invalid LLM parameters
        with pytest.raises(Exception):
            TelegramBotConfig(
                telegram_token="123:token",
                webhook_base_url="https://secure.com",
                llm_temperature=5.0,  # Out of range
            )

    def test_default_configuration_validity(self):
        """Test that default configuration is valid."""
        settings = TelegramBotConfig(
            telegram_token="123:valid_token",
            webhook_base_url="https://valid.example.com",
        )

        assert len(settings.monitored_folders) > 0
        assert len(settings.response_templates) > 0
        assert settings.llm_provider in ["openai", "anthropic"]
        assert settings.llm_max_tokens >= 50


@pytest.mark.asyncio
class TestErrorHandling:
    """Test error handling across components."""

    async def test_invalid_update_data(self, test_settings):
        """Test handling of invalid update data."""
        with patch("telegram_models.Bot"), patch("telegram_models.httpx.AsyncClient"):
            service = TelegramBotService(test_settings)

            # Should not crash with invalid data
            await service.process_update({"invalid": "structure"})

            # Should not crash with missing fields
            await service.process_update({"update_id": 1})

    @patch("telegram_models.LLMRunner")
    async def test_llm_service_unavailable(self, mock_llm_runner, test_settings):
        """Test behavior when LLM service fails."""
        mock_llm_runner.call_structured.side_effect = Exception("LLM unavailable")

        with patch("telegram_models.Bot") as mock_bot:
            mock_bot_instance = AsyncMock()
            mock_bot.return_value = mock_bot_instance

            service = TelegramBotService(test_settings)
            service.bot = mock_bot_instance

            update_data = {
                "update_id": 1,
                "message": {
                    "message_id": 1,
                    "chat": {"id": 123, "type": "private"},
                    "date": 1640995200,
                    "text": "important message",
                },
            }

            # Should fallback to template response
            await service.process_update(update_data)

            # Should still send some response
            mock_bot_instance.send_message.assert_called()
