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
# ]
# ///

"""Telegram bot with FastAPI webhook and agents LLM integration."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, HTTPException
import uvicorn

from .telegram_models import TelegramBotConfig, TelegramBotService
from .telegram_template import verify_agents_integration


# Global bot service
bot_service: TelegramBotService | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager with proper setup and teardown."""
    global bot_service

    try:
        # Verify agents integration first
        if not verify_agents_integration():
            logging.error("Agents library integration verification failed")
            raise RuntimeError("Agents library not properly configured")

        # Create configuration and service
        config = TelegramBotConfig()
        bot_service = TelegramBotService(config)

        # Setup webhook
        await bot_service.setup_webhook()
        logging.info(f"Telegram bot started with webhook: {config.webhook_url}")

        yield

    except Exception as e:
        logging.error(f"Bot startup failed: {e}")
        raise

    finally:
        # Cleanup on shutdown
        if bot_service:
            await bot_service.shutdown()
        logging.info("Bot shutdown complete")


# Create FastAPI app with lifespan
app = FastAPI(
    title="Telegram Bot with Agents",
    description="Production Telegram bot with LLM integration",
    version="0.2.1",
    lifespan=lifespan,
)


@app.post("/webhook")
async def webhook_handler(request: Request) -> dict[str, str]:
    """Handle incoming telegram webhook with comprehensive error handling."""
    if not bot_service:
        logging.error("Bot service not initialized")
        raise HTTPException(status_code=503, detail="Bot service unavailable")

    try:
        # Parse incoming update
        update_data = await request.json()

        # Log incoming webhook for debugging
        logging.debug(f"Received webhook update: {update_data.get('update_id', 'unknown')}")

        # Process update through bot service
        await bot_service.process_update(update_data)

        return {"status": "ok", "processed": "true"}

    except Exception as e:
        logging.error(f"Webhook processing error: {e}")
        # Return success to Telegram to avoid retries, but log the error
        return {"status": "error", "message": str(e), "processed": "false"}


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Health check endpoint with service status."""
    status = "healthy" if bot_service else "initializing"
    return {"status": status, "service": "telegram-bot-agents", "version": "0.2.1"}


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint with basic info."""
    return {
        "service": "Telegram Bot with Agents",
        "status": "running",
        "endpoints": {"webhook": "/webhook", "health": "/health"},
    }


def run():
    """Main entry point for running the bot."""
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        handlers=[logging.StreamHandler(), logging.FileHandler("telegram_bot.log")],
    )

    # Log startup
    logging.info("Starting Telegram Bot with Agents LLM Integration")

    # Run FastAPI server
    uvicorn.run(
        "telegram_agent.main:app",
        host="0.0.0.0",
        port=8000,
        reload=False,  # Disable reload for production
        log_level="info",
    )


if __name__ == "__main__":
    run()
