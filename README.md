# Telegram Bot with Agents LLM Integration

A production-ready Telegram bot built with FastAPI, Pydantic, and the [Bullish-Design/agents](https://github.com/Bullish-Design/agents) library for sophisticated LLM-powered message processing.

## Overview

This bot automatically logs all incoming Telegram messages and provides intelligent LLM-generated responses for messages in monitored folders/categories. It combines the power of the agents library's template system with real-time Telegram message processing.

### Key Features

- **Universal Message Logging**: All messages logged to structured JSONL files
- **Intelligent Folder Detection**: Categorizes messages based on content/chat titles
- **LLM-Powered Responses**: Uses agents library for sophisticated AI responses
- **Template-Based Processing**: Configurable prompt templates via markdown files  
- **Production Ready**: FastAPI webhooks, graceful shutdown, error handling
- **Multiple LLM Providers**: OpenAI, Anthropic support via agents library

## Architecture

```
┌─────────────────┐    ┌───────────────────┐    ┌─────────────────┐
│   Telegram      │    │   FastAPI Bot     │    │   Agents LLM    │
│   Webhook       │───▶│   Service         │───▶│   Templates     │
│                 │    │                   │    │                 │
└─────────────────┘    └───────────────────┘    └─────────────────┘
                                │                         │
                                ▼                         ▼
                       ┌─────────────────┐    ┌─────────────────┐
                       │  Message Logger │    │  Response Gen   │
                       │  (JSONL)        │    │  (Structured)   │
                       └─────────────────┘    └─────────────────┘
```

### Core Components

#### TelegramBotService
Main service orchestrating webhook handling, message processing, and response generation.

#### Message Processing Pipeline
1. **FolderDetector**: Categorizes messages by keywords in chat titles/content
2. **LLMResponseGenerator**: Uses agents library for intelligent response generation
3. **MessageLogger**: Structured logging to JSONL with full context

#### Agents Integration
- **TelegramMessageTemplate**: Extends `TemplateBase` for LLM processing
- **LLMRunner**: Structured LLM calls with response validation
- **ConfigManager**: Centralized configuration management

## Examples

### Example 1: Alert Processing

**Input Message** (in "Emergency Alerts" chat):
```
Server down in production! Database connection lost.
```

**Bot Response**:
```json
{
  "response": "🚨 Critical alert received! Emergency team notified. Investigating database connection immediately.",
  "tone": "urgent", 
  "action_required": true,
  "priority": "high"
}
```

**Logged Data**:
```json
{
  "timestamp": "2024-08-30T15:30:45.123Z",
  "message_id": 1234,
  "chat_id": -567890,
  "text": "Server down in production! Database connection lost.",
  "folder_detected": "alerts",
  "llm_response": "🚨 Critical alert received! Emergency team notified...",
  "auto_response_sent": true
}
```

### Example 2: Important Team Message

**Input Message** (in "Important Updates" chat):
```
Q4 budget review meeting moved to Thursday 2PM
```

**Bot Response**:
```json
{
  "response": "📋 Important update logged! Budget review meeting rescheduled - team will be notified.",
  "tone": "professional",
  "action_required": true, 
  "priority": "medium"
}
```

### Example 3: General Message (No Auto-Response)

**Input Message** (in "General Chat"):
```
Anyone know a good coffee shop nearby?
```

**Logged Only** (no automatic response):
```json
{
  "timestamp": "2024-08-30T15:35:12.456Z", 
  "message_id": 1235,
  "chat_id": -567891,
  "text": "Anyone know a good coffee shop nearby?",
  "folder_detected": null,
  "auto_response_sent": false
}
```

## Setup Guide

### Prerequisites

- Python 3.11+
- UV package manager
- Telegram account
- OpenAI or Anthropic API key

### 1. Telegram Bot Creation

#### Create Bot via BotFather

1. Open Telegram and search for `@BotFather`
2. Start conversation: `/start`
3. Create new bot: `/newbot`
4. Choose bot name: `Your Company Alert Bot`
5. Choose username: `your_company_alerts_bot` (must end in 'bot')
6. Save the bot token (format: `123456789:ABC-DEF1234ghIkl-zyx57W2v1u123ew11`)

#### Configure Bot Settings

```bash
# Set bot privacy (allows reading group messages)
/setprivacy
@your_company_alerts_bot
Disable

# Optional: Set commands
/setcommands
@your_company_alerts_bot
help - Show help information
status - Check bot status
```

### 2. Local Development Setup

#### Install Dependencies

```bash
# Create project directory
mkdir telegram-bot && cd telegram-bot

# Run launcher (auto-installs from git repos)
uv run telegram_launcher.py
```

#### Environment Configuration

Copy and edit configuration files:
```bash
cp .env.example .env
cp pyproject.toml.example pyproject.toml
```

Edit `.env`:
```bash
TELEGRAM_TOKEN=123456789:ABC-DEF1234ghIkl-zyx57W2v1u123ew11
WEBHOOK_URL=http://localhost:8000
OPENAI_API_KEY=sk-your-key-here
```

#### Template Configuration

Copy and customize templates:
```bash
cp .agents/templates/telegram/telegram.md.example .agents/templates/telegram/telegram.md
cp .agents/templates/telegram/telegram.py.example .agents/templates/telegram/telegram.py
```

### 3. Launch Bot

```bash
uv run telegram_launcher.py
```

Bot runs on `http://localhost:8000` with webhook endpoint at `/webhook`.

### 4. Testing

#### Test Basic Functionality

1. Send message to bot in direct chat
2. Check logs: `tail -f telegram_messages.jsonl`
3. Verify webhook: `/health` endpoint

#### Test Folder Detection

1. Create group chat with "Important Updates" in title
2. Add bot to group  
3. Send test message
4. Verify auto-response and logging

#### Test LLM Integration

1. Send message in monitored folder
2. Check for structured LLM response
3. Verify response quality and relevance

### Troubleshooting

#### Common Issues

**Webhook Not Receiving Updates**:
- Check webhook URL is HTTPS
- Verify bot token is correct
- Check firewall/proxy settings
- Test with `getWebhookInfo`

**LLM Responses Not Working**:
- Verify API keys in `.env`
- Check agents library installation
- Review template configuration
- Check model availability

**Bot Not Responding in Groups**:
- Disable bot privacy via BotFather
- Add bot as admin if needed
- Check group permissions

### Troubleshooting

**Bot Not Responding**:
- Check bot token in `.env`
- Verify smee forwarding is running
- Ensure bot privacy disabled for groups

**Smee Forwarding Issues**:
- Check smee URL is correct
- Verify local server running on port 8000
- Check `telegram_webhooks.jsonl` for received events

**LLM Responses Failing**:
- Verify API key in `.env`
- Check template files exist and configured
- Review server logs for errors

### File Structure

```
telegram-bot/
├── telegram_launcher.py         # Main launcher with setup
├── telegram_smee.py            # Smee.io webhook forwarding
├── .env.example                # Environment template
├── pyproject.toml.example      # Project configuration
├── .agents/                    # Agents library structure
│   ├── templates/
│   │   └── telegram/
│   │       ├── telegram.md.example
│   │       └── telegram.py.example
│   └── logs/
├── telegram_messages.jsonl     # Bot message logs
└── telegram_webhooks.jsonl     # Smee webhook logs
```

## File Structure

```
telegram-bot-agents/
├── telegram_bot.py              # Main FastAPI application
├── telegram_models.py           # Pydantic models and services
├── telegram_template.py         # Agents template integration
├── telegram.md                  # LLM prompt template
├── pyproject.toml               # Project configuration
├── .env                         # Environment variables
├── .agents/                     # Agents library structure
│   ├── templates/
│   │   ├── base.py
│   │   └── telegram/
│   │       ├── telegram.md
│   │       └── telegram.py
│   └── logs/
└── telegram_messages.jsonl      # Message logs
```

This setup provides a robust, production-ready Telegram bot with sophisticated AI capabilities powered by the agents library.