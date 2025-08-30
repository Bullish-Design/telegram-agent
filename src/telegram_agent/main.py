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
# ]
# ///

"""Telegram bot with FastAPI webhook and agents LLM integration."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from telegram import Bot

import uvicorn

from .telegram_models import TelegramBotConfig, TelegramBotService, TelegramUpdate


# Global bot service
bot_service: TelegramBotService | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    global bot_service

    config = TelegramBotConfig()
    bot_service = TelegramBotService(config)

    await bot_service.setup_webhook()
    logging.info("Telegram bot started")

    yield

    if bot_service:
        await bot_service.shutdown()
    logging.info("Bot shutdown complete")


app = FastAPI(title="Telegram Bot with Agents", lifespan=lifespan)


@app.post("/webhook")
async def webhook_handler(request: Request) -> dict[str, str]:
    """Handle incoming telegram webhook."""
    try:
        update_data = await request.json()
        if bot_service:
            await bot_service.process_update(update_data)
        return {"status": "ok"}
    except Exception as e:
        logging.error(f"Webhook error: {e}")
        return {"status": "error", "message": str(e)}


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "healthy"}


# if __name__ == "__main__":
def run():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    uvicorn.run("telegram_agent.main:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    run()
