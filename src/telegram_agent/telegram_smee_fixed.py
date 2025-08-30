#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "typer>=0.12.0",
#     "requests>=2.31.0",
#     "requests-sse>=0.1.0",
#     "rich>=13.0.0",
#     "pydantic>=2.5.0",
#     "python-dotenv>=1.1.1",
# ]
# ///

"""Smee.io client for Telegram bot webhook forwarding with typer CLI."""

from __future__ import annotations

import json
import logging
import signal
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import requests
import typer
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from requests_sse import EventSource
from rich.console import Console
from rich.panel import Panel

# Load environment variables
load_dotenv()

# Create typer app and console
app = typer.Typer(help="Smee.io client for Telegram webhook forwarding", no_args_is_help=True)
console = Console()

# Setup logging
logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s: %(message)s")
LOG = logging.getLogger("telegram_smee")


class SmeeEvent(BaseModel):
    """Smee webhook event model with enhanced validation."""

    timestamp: datetime = Field(default_factory=datetime.now)
    smee_url: str = Field(description="Source smee.io URL")
    target_url: str | None = Field(default=None, description="Target forwarding URL")
    headers: dict[str, str] = Field(default_factory=dict)
    body: dict[str, Any] = Field(default_factory=dict)
    raw_data: str = Field(description="Raw event data")
    success: bool = Field(default=False, description="Whether forwarding succeeded")


class SmeeClient:
    """Enhanced smee.io client for Telegram webhook forwarding."""

    def __init__(self, log_file: Path = Path("telegram_webhooks.jsonl")):
        self.log_file = log_file
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.timeout = 10

    def decode_event(self, raw_data: str) -> tuple[dict[str, str], dict[str, Any]]:
        """Decode smee event payload with error handling."""
        try:
            obj = json.loads(raw_data)
            body = obj.get("body", {})

            # Extract headers, excluding internal smee fields
            headers = {
                k: str(v)
                for k, v in obj.items()
                if k not in ("query", "body", "host") and isinstance(v, (str, int, float))
            }

            return headers, body

        except json.JSONDecodeError as e:
            LOG.error(f"Failed to decode event: {e}")
            return {}, {}
        except Exception as e:
            LOG.error(f"Unexpected decode error: {e}")
            return {}, {}

    def log_event(self, event: SmeeEvent) -> None:
        """Log event to JSONL file with error handling."""
        try:
            with self.log_file.open("a", encoding="utf-8") as f:
                f.write(event.model_dump_json() + "\n")
        except Exception as e:
            LOG.error(f"Failed to log event: {e}")

    def pretty_print_event(self, raw_data: str) -> None:
        """Display formatted webhook payload."""
        headers, body = self.decode_event(raw_data)

        console.print("[bold yellow]Telegram Webhook Received[/bold yellow]")

        # Show telegram-specific info if available
        if "update_id" in body:
            console.print(f"Update ID: {body['update_id']}")

        if "message" in body:
            msg = body["message"]
            chat_info = msg.get("chat", {})
            console.print(f"Message ID: {msg.get('message_id', 'N/A')}")
            console.print(f"Chat ID: {chat_info.get('id', 'N/A')}")
            console.print(f"Chat Type: {chat_info.get('type', 'N/A')}")

            text = msg.get("text", msg.get("caption", "No text"))
            if text:
                truncated = text[:100] + "..." if len(text) > 100 else text
                console.print(f"Text: {truncated}")

        # Show body in panel for debugging
        console.print(Panel(json.dumps(body, indent=2), title="Webhook Payload", expand=False))

    def forward_event(self, target_url: str, raw_data: str) -> bool:
        """Forward webhook to local server with proper error handling."""
        headers, body = self.decode_event(raw_data)

        try:
            # Prepare forwarding request
            json_body = json.dumps(body)
            forward_headers = {
                "Content-Type": "application/json",
                "User-Agent": "TelegramSmeeClient/1.0",
            }

            # Add relevant original headers (excluding problematic ones)
            for key, value in headers.items():
                if key.lower() not in ("content-length", "host", "connection"):
                    forward_headers[key] = value

            # Forward request
            response = self.session.post(target_url, data=json_body, headers=forward_headers, timeout=10)

            success = response.status_code == 200
            if success:
                # print("")
                LOG.info(f"Forwarded to {target_url} -> HTTP {response.status_code}")
            else:
                LOG.warning(f"Forward failed -> HTTP {response.status_code}: {response.text[:100]}")

            return success

        except requests.Timeout:
            LOG.error(f"Forward timeout to {target_url}")
            return False
        except requests.RequestException as e:
            LOG.error(f"Forward request failed: {e}")
            return False
        except Exception as e:
            LOG.error(f"Unexpected forward error: {e}")
            return False

    def stream_events(self, smee_url: str):
        """Stream events from smee.io URL with reconnection."""
        # LOG.info(f"Connecting to smee.io: {smee_url}")

        try:
            # LOG.info("Trying to connect...")
            with EventSource(smee_url, timeout=None) as event_source:
                # LOG.info("Connected. Listening for events...")
                for event in event_source:
                    # LOG.info(f"    Received event: {event}\n")
                    if event.type == "message" and event.data:
                        yield event.data

        except KeyboardInterrupt:
            LOG.info("Stopped by user")
            raise
        except Exception as e:
            LOG.error(f"Stream error: {e}")
            raise


@app.command()
def create() -> None:
    """Create new smee.io channel and show setup instructions."""
    console.print("[bold green]Creating new smee.io channel...[/bold green]")
    console.print("\n[bold]Steps:[/bold]")
    console.print("1. Go to: https://smee.io")
    console.print("2. Click 'Start a new channel'")
    console.print("3. Copy the generated URL (e.g., https://smee.io/abc123)")
    console.print("4. Use that URL as your WEBHOOK_URL in .env")
    console.print("5. Run: [bold]telegram-smee forward <smee-url>[/bold]")

    console.print("\n[bold yellow]Telegram Bot Setup:[/bold yellow]")
    console.print("Set webhook with curl:")
    console.print("curl -X POST 'https://api.telegram.org/bot<TOKEN>/setWebhook' \\")
    console.print("  -H 'Content-Type: application/json' \\")
    console.print('  -d \'{"url": "https://smee.io/YOUR_CHANNEL_ID"}\'')


@app.command()
def forward(
    smee_url: str = typer.Argument(help="Smee.io channel URL"),
    target: str = typer.Option("http://localhost:8000/webhook", help="Local webhook endpoint"),
    log_file: Path = typer.Option(Path("telegram_webhooks.jsonl"), help="Log file for events"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output"),
) -> None:
    """Forward Telegram webhooks from smee to local server."""

    if verbose:
        LOG.setLevel(logging.DEBUG)

    client = SmeeClient(log_file)

    console.print(f"[bold green]Forwarding Telegram webhooks[/bold green]")
    console.print(f"From: {smee_url}")
    console.print(f"To: {target}")
    console.print(f"Logs: {log_file}")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")

    # Setup graceful shutdown
    def signal_handler(signum, frame):
        console.print("\n[yellow]Forwarding stopped by user[/yellow]")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    event_count = 0

    try:
        for raw_data in client.stream_events(smee_url):
            event_count += 1

            # Create event record
            headers, body = client.decode_event(raw_data)
            success = client.forward_event(target, raw_data)

            event = SmeeEvent(
                smee_url=smee_url, target_url=target, headers=headers, body=body, raw_data=raw_data, success=success
            )

            # Log event
            client.log_event(event)

            # Display telegram-specific info
            if "message" in body:
                msg = body["message"]
                chat_id = msg.get("chat", {}).get("id", "Unknown")
                text = msg.get("text", msg.get("caption", "No text"))
                text_preview = text[:40] + "..." if len(text) > 40 else text

                status = "✓" if success else "✗"
                console.print(f"{status} Event {event_count} | Chat {chat_id} | {text_preview}")

                if verbose:
                    client.pretty_print_event(raw_data)
                    console.print("-" * 50)
            else:
                status = "✓" if success else "✗"
                console.print(f"{status} Event {event_count} | Non-message update")

    except KeyboardInterrupt:
        console.print(f"\n[yellow]Forwarding stopped after {event_count} events[/yellow]")
    except Exception as e:
        console.print(f"[red]Error during forwarding: {e}[/red]")
        LOG.error(f"Stream error: {e}")


@app.command()
def watch(
    smee_url: str = typer.Argument(help="Smee.io channel URL"),
    log_file: Path = typer.Option(Path("telegram_webhooks.jsonl"), help="Log file for webhook events"),
) -> None:
    """Watch smee channel and display Telegram webhooks without forwarding."""
    client = SmeeClient(log_file)

    console.print(f"[bold blue]Watching Telegram webhooks from:[/bold blue] {smee_url}")
    console.print(f"[dim]Logging to: {log_file}[/dim]")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")

    # Setup graceful shutdown
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))

    event_count = 0

    try:
        for raw_data in client.stream_events(smee_url):
            event_count += 1

            # Create event record
            headers, body = client.decode_event(raw_data)
            event = SmeeEvent(smee_url=smee_url, headers=headers, body=body, raw_data=raw_data)

            # Log and display
            client.log_event(event)
            client.pretty_print_event(raw_data)
            console.print(f"Event #{event_count}")
            console.print("-" * 50)

    except KeyboardInterrupt:
        console.print(f"\n[yellow]Stopped watching after {event_count} events[/yellow]")


@app.command()
def status(log_file: Path = typer.Option(Path("telegram_webhooks.jsonl"), help="Log file to analyze")) -> None:
    """Show status and statistics of logged webhooks."""
    if not log_file.exists():
        console.print(f"[yellow]No log file found: {log_file}[/yellow]")
        console.print("Run [bold]telegram-smee watch[/bold] or [bold]forward[/bold] first")
        return

    events = []
    with log_file.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

    if not events:
        console.print("[yellow]No events in log file[/yellow]")
        return

    # Calculate statistics
    total_events = len(events)
    successful_forwards = sum(1 for e in events if e.get("success", False))

    console.print(f"[bold]Telegram Webhook Statistics[/bold]")
    console.print(f"Total events: {total_events}")
    console.print(f"Successful forwards: {successful_forwards}/{total_events}")
    console.print(f"Log file: {log_file}")

    # Show recent events
    recent = events[-5:] if len(events) >= 5 else events
    console.print(f"\n[bold]Recent Events:[/bold]")

    for event in recent:
        timestamp = event.get("timestamp", "Unknown")[:19]  # Trim to readable format
        body = event.get("body", {})
        success = "✓" if event.get("success", False) else "✗"

        if "message" in body:
            msg = body["message"]
            chat_id = msg.get("chat", {}).get("id", "Unknown")
            text = msg.get("text", msg.get("caption", "No text"))
            text_preview = text[:30] + "..." if len(text) > 30 else text
            console.print(f"  {success} {timestamp} | Chat {chat_id} | {text_preview}")
        else:
            console.print(f"  {success} {timestamp} | Non-message update")


@app.command()
def quick_start(
    smee_url: str = typer.Argument(help="Your smee.io channel URL"),
    bot_token: str = typer.Option(None, help="Telegram bot token (or set TELEGRAM_TOKEN env var)"),
) -> None:
    """Quick setup: configure webhook and start forwarding."""
    import os

    # Get bot token from env or parameter
    token = bot_token or os.getenv("TELEGRAM_TOKEN")
    if not token:
        console.print("[red]Error: Bot token required[/red]")
        console.print("Set TELEGRAM_TOKEN env var or use --bot-token")
        raise typer.Exit(1)

    # Configure Telegram webhook
    console.print("[bold]Configuring Telegram webhook...[/bold]")
    try:
        webhook_response = requests.post(
            f"https://api.telegram.org/bot{token}/setWebhook", json={"url": smee_url}, timeout=10
        )

        if webhook_response.status_code == 200:
            result = webhook_response.json()
            if result.get("ok"):
                console.print("[green]✓ Webhook configured successfully[/green]")
            else:
                console.print(f"[red]✗ Webhook setup failed: {result}[/red]")
                raise typer.Exit(1)
        else:
            console.print(f"[red]✗ HTTP {webhook_response.status_code}: {webhook_response.text}[/red]")
            raise typer.Exit(1)

    except requests.RequestException as e:
        console.print(f"[red]✗ Webhook request failed: {e}[/red]")
        raise typer.Exit(1)

    # Start forwarding immediately
    console.print(f"\n[bold]Starting webhook forwarding...[/bold]")
    console.print(f"From: {smee_url}")
    console.print(f"To: http://localhost:8000/webhook")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")

    # Use the forward command logic
    client = SmeeClient()

    def signal_handler(signum, frame):
        console.print("\n[yellow]Quick start stopped[/yellow]")
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)

    event_count = 0

    try:
        for raw_data in client.stream_events(smee_url):
            event_count += 1

            headers, body = client.decode_event(raw_data)
            console.print(f"\n[bold]Event #{event_count} received[/bold]")
            # console.print(f"{body}\n")
            success = client.forward_event("http://localhost:8000/webhook", raw_data)
            console.print(f"\n    Event #{event_count} forwarded: {'Success' if success else 'Failed'}\n")
            # Log event
            event = SmeeEvent(
                smee_url=smee_url,
                target_url="http://localhost:8000/webhook",
                headers=headers,
                body=body,
                raw_data=raw_data,
                success=success,
            )
            client.log_event(event)

            # Show status
            if "message" in body:
                msg = body["message"]
                chat_id = msg.get("chat", {}).get("id", "Unknown")
                text = msg.get("text", msg.get("caption", "No text"))
                text_preview = text[:40] + "..." if len(text) > 40 else text
                status = "✓" if success else "✗"
                console.print(f"{status} Event {event_count} | Chat {chat_id} | {text_preview}")
            else:
                status = "✓" if success else "✗"
                console.print(f"{status} Event {event_count} | Non-message update")

    except KeyboardInterrupt:
        console.print(f"\n[yellow]Quick start stopped after {event_count} events[/yellow]")


@app.command()
def setup() -> None:
    """Show complete setup instructions for Telegram + Smee."""
    console.print("[bold green]Telegram Bot + Smee.io Setup Guide[/bold green]\n")

    console.print("[bold]1. Create Smee Channel:[/bold]")
    console.print("   • Go to https://smee.io")
    console.print("   • Click 'Start a new channel'")
    console.print("   • Copy URL (e.g., https://smee.io/abc123)\n")

    console.print("[bold]2. Configure Environment:[/bold]")
    console.print("   • Copy .env.example to .env")
    console.print("   • Set TELEGRAM_TOKEN from @BotFather")
    console.print("   • Set WEBHOOK_URL to your smee.io URL")
    console.print("   • Set OpenAI or Anthropic API key\n")

    console.print("[bold]3. Start Local Bot Server:[/bold]")
    console.print("   uv run telegram-launcher  # Runs on localhost:8000\n")

    console.print("[bold]4. Start Smee Forwarding:[/bold]")
    console.print("   uv run telegram-smee forward https://smee.io/YOUR_CHANNEL_ID\n")

    console.print("[bold]5. Test:[/bold]")
    console.print("   • Send message to your bot")
    console.print("   • Check console for forwarded webhooks")
    console.print("   • Verify bot responds appropriately\n")

    console.print("[dim]Note: Keep both server and smee forwarding running[/dim]")


if __name__ == "__main__":
    app()
