#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "telegram-agent @ git+https://github.com/Bullish-Design/telegram-agent.git",
#     "agents @ git+https://github.com/Bullish-Design/agents.git",
#     "uvicorn>=0.24.0",
#     "python-dotenv>=1.1.1",
# ]
# ///

"""Telegram bot launcher with automatic setup and initialization."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

from dotenv import load_dotenv

# Direct agents imports (installation assumed)
from agents.core.config import config_manager
from agents.cli.main import copy_default_templates


class TelegramBotLauncher:
    """Handles telegram bot initialization and startup."""

    def __init__(self):
        self.project_root = Path.cwd()
        self.agents_dir = self.project_root / ".agents"

    def setup_environment(self) -> bool:
        """Load environment and setup logging."""
        load_dotenv()

        logging.basicConfig(
            level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
        )

        return True

    def create_config_files(self) -> None:
        """Create example configuration files if missing."""
        config_files = {
            ".env.example": self.project_root / ".env.example",
            "pyproject.toml.example": self.project_root / "pyproject.toml.example",
        }

        for name, path in config_files.items():
            if not path.exists():
                path.touch()
                print(f"Created {name} - copy to {path.stem} and configure")

    def create_telegram_templates(self, telegram_dir: Path) -> None:
        """Create telegram template example files."""
        template_files = {
            "telegram.md.example": telegram_dir / "telegram.md.example",
            "telegram.py.example": telegram_dir / "telegram.py.example",
        }

        for name, path in template_files.items():
            if not path.exists():
                path.touch()
                print(f"Created {name}")

    def initialize_agents(self) -> bool:
        """Initialize agents structure and telegram templates.

        Assumes the 'agents' package is installed and available.
        """
        # Ensure .agents directory structure exists and copy defaults
        if not self.agents_dir.exists():
            logging.info("Initializing .agents directory")
            config_manager.create_directory_structure()
            copy_default_templates()

        telegram_dir = config_manager.get_template_dir("telegram")
        if not telegram_dir.exists():
            telegram_dir.mkdir(parents=True, exist_ok=True)
            self.create_telegram_templates(telegram_dir)

        return True

    def validate_environment(self) -> bool:
        """Validate required configuration."""
        required_vars = ["TELEGRAM_TOKEN", "WEBHOOK_URL"]
        missing = [var for var in required_vars if not os.getenv(var)]

        if missing:
            logging.error(f"Missing environment variables: {missing}")
            return False

        if not os.getenv("OPENAI_API_KEY") and not os.getenv("ANTHROPIC_API_KEY"):
            logging.error("Missing LLM API key")
            return False

        return True

    def start_server(self) -> None:
        """Start FastAPI server."""
        try:
            from telegram_agent.main import app
            import uvicorn

            logging.info("Starting server...")
            uvicorn.run(app, host="0.0.0.0", port=8000)

        except ImportError:
            logging.error("telegram-agent library not found")
            sys.exit(1)
        except Exception as e:
            logging.error(f"Startup failed: {e}")
            sys.exit(1)

    def run(self) -> None:
        """Setup and launch."""
        if not self.setup_environment():
            sys.exit(1)

        self.create_config_files()

        if not self.initialize_agents():
            sys.exit(1)

        if not self.validate_environment():
            print("Configure .env file with required tokens")
            sys.exit(1)

        self.start_server()


def main() -> None:
    """Entry point."""
    launcher = TelegramBotLauncher()
    launcher.run()


if __name__ == "__main__":
    main()
