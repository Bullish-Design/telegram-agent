#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "fastapi>=0.104.0",
#     "uvicorn>=0.24.0",
#     "pydantic>=2.5.0",
#     "httpx>=0.25.0",
#     "python-telegram-bot>=20.6",
#     "agents @ git+https://github.com/Bullish-Design/agents.git",
#     "pydantic-settings>=2.10.1",
#     "python-dotenv>=1.1.1",
# ]
# ///

"""Telegram bot launcher with automatic setup and initialization."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv


class TelegramBotLauncher:
    """Handles telegram bot initialization and startup."""

    def __init__(self):
        self.project_root = Path.cwd()
        self.agents_dir = self.project_root / ".agents"

    def setup_environment(self) -> bool:
        """Load environment and setup logging."""
        # Load environment variables
        load_dotenv()

        # Configure logging
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
            handlers=[logging.StreamHandler(), logging.FileHandler("telegram_launcher.log")],
        )

        logging.info("Environment setup complete")
        return True

    def initialize_agents(self) -> bool:
        """Initialize agents structure and telegram templates."""
        try:
            # Import agents after ensuring it's available
            from agents.core.config import config_manager
            from agents.cli.main import copy_default_templates

            # Initialize .agents directory structure
            if not self.agents_dir.exists():
                logging.info("Creating .agents directory structure")
                config_manager.create_directory_structure()
                copy_default_templates()

            # Ensure telegram template directory exists
            telegram_dir = config_manager.get_template_dir("telegram")
            if not telegram_dir.exists():
                telegram_dir.mkdir(parents=True, exist_ok=True)
                logging.info(f"Created telegram template directory: {telegram_dir}")

            # Create telegram template files if missing
            self._create_telegram_template_files(telegram_dir)

            # Coordinate configuration
            self._setup_agents_config()

            logging.info("Agents initialization complete")
            return True

        except ImportError as e:
            logging.error(f"Agents library not available: {e}")
            return False
        except Exception as e:
            logging.error(f"Agents initialization failed: {e}")
            return False

    def _create_telegram_template_files(self, telegram_dir: Path) -> None:
        """Create telegram template files if they don't exist."""
        template_md = telegram_dir / "telegram.md"
        template_py = telegram_dir / "telegram.py"

        if not template_md.exists():
            # Copy our template content
            template_content = self._get_template_markdown()
            template_md.write_text(template_content, encoding="utf-8")
            logging.info(f"Created template: {template_md}")

        if not template_py.exists():
            # Create minimal template.py
            template_py_content = '''"""Telegram template module."""

from telegram_agent.telegram_template import TelegramMessageTemplate

def create_template(**kwargs):
    """Create telegram template instance."""
    return TelegramMessageTemplate(**kwargs)
'''
            template_py.write_text(template_py_content, encoding="utf-8")
            logging.info(f"Created template Python file: {template_py}")

    def _get_template_markdown(self) -> str:
        """Get the telegram template markdown content."""
        # This should match the content from telegram_template.md artifact
        return """# Telegram Bot Assistant

You are a professional Telegram bot assistant that processes messages and generates appropriate responses.

## Task

Analyze the incoming Telegram message and generate a structured response that includes:
- A helpful response message (under 200 characters)
- The appropriate tone for the response
- Whether follow-up action is required
- Priority level based on message content

## Context

- **User**: {user_name}
- **Chat**: {chat_title}
- **Category**: {folder}
- **Message**: {message_text}

## Response Guidelines

### Tone Matching
- **Professional**: For business/work contexts, formal announcements
- **Friendly**: For casual conversation, general questions
- **Urgent**: For alerts, warnings, time-sensitive issues
- **Casual**: For informal chats, personal messages

### Priority Assessment
- **Critical**: System failures, emergencies, security issues
- **High**: Important updates, deadlines, alerts
- **Medium**: General business, notifications, questions
- **Low**: Casual conversation, non-urgent requests

### Category-Specific Behavior

#### Alerts/Emergency
- Acknowledge immediately and show understanding of urgency
- Use urgent tone
- Always mark action_required as true
- Set priority high or critical

#### Important
- Acknowledge receipt and priority handling
- Use professional tone
- Consider if follow-up action needed
- Set priority medium or high

#### General
- Be helpful and friendly
- Match user's tone appropriately
- Set priority low or medium

## Response Format

Return structured JSON with exactly these fields:

```json
{
  "response": "Your message text (max 200 characters)",
  "tone": "professional|friendly|urgent|casual",
  "action_required": true|false,
  "priority": "low|medium|high|critical",
  "confidence": 0.8
}
```

## Important Requirements

- Keep responses concise and under 200 characters
- Be genuinely helpful, not just acknowledge receipt
- Match tone to context and urgency
- Confidence should reflect how certain you are about the appropriate response
- Return ONLY valid JSON, no other text or markdown formatting
"""

    def _setup_agents_config(self) -> None:
        """Setup agents configuration coordination."""
        try:
            from agents.core.config import config_manager

            # Read our bot configuration
            from .telegram_models import TelegramBotConfig

            bot_config = TelegramBotConfig()

            # Update agents config with our settings
            config_manager.reload_config()
            config = config_manager.config
            logging.info(f"Current agents config: {config}")
            """
            config_manager.update_llm_config(
                provider=bot_config.llm_provider,
                model=bot_config.llm_model,
                max_tokens=bot_config.llm_max_tokens,
                temperature=bot_config.llm_temperature,
            )
            """

            logging.info("Agents configuration coordinated")

        except Exception as e:
            logging.warning(f"Could not coordinate agents config: {e}")

    def validate_environment(self) -> bool:
        """Validate required configuration."""
        required_vars = ["TELEGRAM_TOKEN"]
        missing = [var for var in required_vars if not os.getenv(var)]

        if missing:
            logging.error(f"Missing environment variables: {missing}")
            logging.error("Create .env file with required tokens")
            return False

        # Check for at least one LLM API key
        if not os.getenv("OPENAI_API_KEY") and not os.getenv("ANTHROPIC_API_KEY"):
            logging.error("Missing LLM API key (OPENAI_API_KEY or ANTHROPIC_API_KEY)")
            return False

        # Validate webhook URL
        webhook_url = os.getenv("WEBHOOK_URL", "")
        if not webhook_url:
            logging.error("Missing WEBHOOK_URL environment variable")
            return False

        logging.info("Environment validation passed")
        return True

    def create_example_files(self) -> None:
        """Create example configuration files if missing."""
        env_example = self.project_root / ".env.example"
        if not env_example.exists():
            env_content = """# Telegram Bot Configuration
TELEGRAM_TOKEN=your_bot_token_from_botfather
WEBHOOK_URL=https://your-domain.com

# LLM API Keys (choose one or both)
OPENAI_API_KEY=sk-your-openai-key
ANTHROPIC_API_KEY=sk-ant-your-anthropic-key

# Optional: Override default settings
LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
"""
            env_example.write_text(env_content, encoding="utf-8")
            logging.info("Created .env.example")

    def start_server(self) -> None:
        """Start FastAPI server."""
        try:
            # Import and start the main app
            from .main import app
            import uvicorn

            logging.info("Starting Telegram bot server...")

            uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")

        except ImportError as e:
            logging.error(f"Import error: {e}")
            logging.error("Ensure all dependencies are installed")
            sys.exit(1)
        except Exception as e:
            logging.error(f"Server startup failed: {e}")
            sys.exit(1)

    def run(self) -> None:
        """Setup and launch telegram bot."""
        logging.info("Starting Telegram Bot Launcher")

        # Setup environment
        if not self.setup_environment():
            sys.exit(1)

        # Create example files
        self.create_example_files()

        # Initialize agents integration
        if not self.initialize_agents():
            logging.error("Failed to initialize agents library")
            sys.exit(1)

        # Validate configuration
        if not self.validate_environment():
            logging.error("Environment validation failed")
            logging.error("Please configure .env file with required tokens")
            sys.exit(1)

        # Start the server
        self.start_server()


def main() -> None:
    """Entry point for telegram bot launcher."""
    launcher = TelegramBotLauncher()
    launcher.run()


if __name__ == "__main__":
    main()
