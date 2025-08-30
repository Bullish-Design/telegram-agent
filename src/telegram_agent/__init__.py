"""Telegram Agent - Production Telegram bot with agents LLM integration.

This package provides a comprehensive Telegram bot framework that integrates
with the agents library for sophisticated LLM-powered message processing.

Core Components:
- TelegramBotService: Main bot orchestration service
- TelegramMessageTemplate: Agents library integration for LLM processing  
- FolderDetector: Message categorization and monitoring
- MessageLogger: Structured logging to JSONL
- SmeeClient: Local development webhook forwarding

Usage:
    from telegram_agent import TelegramBotConfig, TelegramBotService
    
    config = TelegramBotConfig()
    service = TelegramBotService(config)
    await service.setup_webhook()
"""

from __future__ import annotations

import logging

# Core models and services
from .telegram_models import (
    # Configuration
    TelegramBotConfig,
    
    # Enums
    ChatType,
    MessageFolder,
    ResponseTone,
    Priority,
    
    # Telegram API models
    TelegramUser,
    TelegramChat,
    TelegramMessage,
    TelegramUpdate,
    
    # Service models
    MessageLogEntry,
    FolderDetector,
    MessageLogger,
    TelegramBotService,
)

# Agents integration
from .telegram_template import (
    TelegramResponse,
    TelegramMessageTemplate,
    create_telegram_template,
    verify_agents_integration,
)

# Version info
__version__ = "0.3.0"
__author__ = "Telegram Agent Team"
__description__ = "Production Telegram bot with agents LLM integration"

# Package exports
__all__ = [
    # Configuration
    "TelegramBotConfig",
    
    # Enums
    "ChatType",
    "MessageFolder", 
    "ResponseTone",
    "Priority",
    
    # Core models
    "TelegramUser",
    "TelegramChat", 
    "TelegramMessage",
    "TelegramUpdate",
    "MessageLogEntry",
    
    # Services
    "TelegramBotService",
    "FolderDetector",
    "MessageLogger",
    
    # Agents integration
    "TelegramResponse",
    "TelegramMessageTemplate",
    "create_telegram_template",
    "verify_agents_integration",
    
    # Metadata
    "__version__",
    "__author__",
    "__description__",
]

# Configure package logging
logging.getLogger(__name__).addHandler(logging.NullHandler())

# Optional: verify agents integration on import
try:
    verify_agents_integration()
    logging.getLogger(__name__).info("Agents integration verified on import")
except Exception as e:
    logging.getLogger(__name__).warning(f"Agents integration check failed: {e}")
