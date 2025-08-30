# Telegram Agent - Refactored Setup Instructions

## What Was Fixed

**Primary Issues Resolved:**
1. **Agents Integration**: The original library created duplicate LLM logic instead of using the agents template system
2. **Configuration Disconnect**: Pydantic settings weren't coordinated with agents config manager
3. **Missing Template Usage**: TelegramMessageTemplate existed but wasn't used by the main service
4. **Import Errors**: Fixed agents library imports and structure
5. **Error Handling**: Added comprehensive error handling and fallbacks

## Quick Start

### 1. Environment Setup

```bash
# Copy environment template
cp .env.example .env

# Edit with your tokens
TELEGRAM_TOKEN=your_bot_token_from_botfather
WEBHOOK_URL=https://smee.io/your-channel-id
OPENAI_API_KEY=sk-your-openai-key
```

### 2. Install and Launch

```bash
# Install dependencies and run
uv run telegram-launcher

# Or run directly
uv run telegram-agent.main:run
```

### 3. Development Webhook Setup

```bash
# Create smee.io channel at https://smee.io
# Then forward webhooks to local server
uv run telegram-smee forward https://smee.io/your-channel-id
```

## Key Changes Made

### TelegramBotService Refactor
- **Before**: Created its own `LLMResponseGenerator` that duplicated agents functionality
- **After**: Uses `TelegramMessageTemplate` from agents library with proper coordination

### Agents Integration Fixed
- **Before**: Agents templates existed but weren't used
- **After**: Proper integration with `config_manager` and `LLMRunner`
- Added configuration coordination between Pydantic settings and agents config

### Error Handling Enhanced
- Added fallback to template responses when LLM fails
- Comprehensive logging throughout the pipeline
- Graceful degradation for service issues

### Configuration Management
- Centralized configuration through `TelegramBotConfig`
- Automatic coordination with agents config manager
- Environment variable validation and helpful error messages

## Usage Examples

### Basic Message Processing
```python
from telegram_agent import TelegramBotConfig, TelegramBotService

config = TelegramBotConfig()
service = TelegramBotService(config)
await service.setup_webhook()
```

### Custom Template Usage
```python
from telegram_agent import create_telegram_template

template = create_telegram_template(
    provider="openai",
    model="gpt-4o-mini",
    temperature=0.8
)

response = template.process_telegram_message(
    message_text="Server is down!",
    user_name="Admin",
    chat_title="Emergency Alerts",
    folder="alerts"
)
```

## File Structure

```
src/telegram_agent/
├── __init__.py              # Package exports
├── main.py                  # FastAPI application  
├── telegram_models.py       # Pydantic models & services
├── telegram_template.py     # Agents integration
├── telegram_launcher.py     # Setup & launcher
├── telegram_smee_client.py  # Development forwarding
└── telegram_template.md     # LLM prompt template
```

## Verification

The library now includes verification functions:

```python
from telegram_agent import verify_agents_integration

if verify_agents_integration():
    print("Agents library working correctly")
```

## Production Deployment

1. Set `WEBHOOK_URL` to your production domain
2. Configure HTTPS endpoint for `/webhook`
3. Set appropriate `LLM_PROVIDER` and API keys
4. Monitor logs in `telegram_messages.jsonl`

The refactored library properly integrates with the agents framework while maintaining the clean Pydantic-based architecture you requested.
