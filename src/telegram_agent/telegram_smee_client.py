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
from pydantic import BaseModel, Field, HttpUrl
from requests_sse import EventSource
from rich.console import Console
from rich.panel import Panel

load_dotenv()

app = typer.Typer(help="Smee.io client for Telegram webhook forwarding")
console = Console()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s"
)
LOG = logging.getLogger("telegram_smee")


class SmeeEvent(BaseModel):
    """Smee webhook event model."""
    
    timestamp: datetime = Field(default_factory=datetime.now)
    smee_url: str
    target_url: str | None = None
    headers: dict[str, str] = Field(default_factory=dict)
    body: dict[str, Any] = Field(default_factory=dict)
    raw_data: str


class SmeeClient:
    """Telegram-focused smee.io client."""
    
    def __init__(self, log_file: Path = Path("telegram_webhooks.jsonl")):
        self.log_file = log_file
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
    
    def decode_event(self, raw_data: str) -> tuple[dict[str, str], dict[str, Any]]:
        """Decode smee event payload."""
        try:
            obj = json.loads(raw_data)
            body = obj.get("body", {})
            headers = {
                k: str(v) for k, v in obj.items() 
                if k not in ("query", "body", "host")
            }
            return headers, body
        except json.JSONDecodeError as e:
            LOG.error(f"Failed to decode event: {e}")
            return {}, {}
    
    def log_event(self, event: SmeeEvent) -> None:
        """Log event to JSONL file."""
        try:
            with self.log_file.open("a", encoding="utf-8") as f:
                f.write(event.model_dump_json() + "\n")
        except Exception as e:
            LOG.error(f"Failed to log event: {e}")
    
    def pretty_print_event(self, raw_data: str) -> None:
        """Display formatted webhook payload."""
        headers, body = self.decode_event(raw_data)
        
        console.print(f"[bold yellow]Telegram Webhook Received[/bold yellow]")
        
        # Show telegram-specific info if available
        if "update_id" in body:
            console.print(f"Update ID: {body['update_id']}")
        
        if "message" in body:
            msg = body["message"]
            console.print(f"Message ID: {msg.get('message_id')}")
            console.print(f"Chat ID: {msg.get('chat', {}).get('id')}")
            console.print(f"Text: {msg.get('text', 'No text')[:100]}")
        
        console.print(Panel(json.dumps(body, indent=2), title="Full Payload"))
    
    def forward_event(self, target_url: str, raw_data: str) -> bool:
        """Forward webhook to local server."""
        headers, body = self.decode_event(raw_data)
        
        try:
            # Convert body back to JSON for posting
            json_body = json.dumps(body)
            
            # Forward with appropriate headers
            forward_headers = {
                "Content-Type": "application/json",
                **{k: v for k, v in headers.items() if k.lower() != "content-length"}
            }
            
            response = requests.post(
                target_url,
                data=json_body,
                headers=forward_headers,
                timeout=10
            )
            
            LOG.info(f"Forwarded to {target_url} -> {response.status_code}")
            return response.status_code == 200
            
        except requests.RequestException as e:
            LOG.error(f"Forward failed: {e}")
            return False
    
    def stream_events(self, smee_url: str):
        """Stream events from smee.io URL."""
        try:
            with EventSource(smee_url, timeout=None) as event_source:
                for event in event_source:
                    if event.type == "message" and event.data:
                        yield event.data
        except KeyboardInterrupt:
            LOG.info("Stopped by user")
        except Exception as e:
            LOG.error(f"Stream error: {e}")


@app.command()
def create() -> None:
    """Create new smee.io channel and show setup instructions."""
    console.print("[bold green]Creating new smee.io channel...[/bold green]")
    console.print("\n1. Go to: https://smee.io")
    console.print("2. Click 'Start a new channel'")
    console.print("3. Copy the generated URL (e.g., https://smee.io/abc123)")
    console.print("4. Use that URL as your Telegram webhook URL")
    console.print("5. Run: [bold]telegram-smee forward <smee-url>[/bold]")
    
    console.print("\n[bold yellow]Telegram Bot Setup:[/bold yellow]")
    console.print("Set webhook: curl -X POST 'https://api.telegram.org/bot<TOKEN>/setWebhook' \\")
    console.print("  -H 'Content-Type: application/json' \\")
    console.print("  -d '{\"url\": \"https://smee.io/YOUR_CHANNEL_ID\"}'")


@app.command()
def watch(
    smee_url: str = typer.Argument(help="Smee.io channel URL"),
    log_file: Path = typer.Option(
        Path("telegram_webhooks.jsonl"), 
        help="Log file for webhook events"
    )
) -> None:
    """Watch smee channel and display Telegram webhooks."""
    client = SmeeClient(log_file)
    
    console.print(f"[bold blue]Watching Telegram webhooks from:[/bold blue] {smee_url}")
    console.print(f"[dim]Logging to: {log_file}[/dim]")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")
    
    # Setup graceful shutdown
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    
    try:
        for raw_data in client.stream_events(smee_url):
            # Create event record
            headers, body = client.decode_event(raw_data)
            event = SmeeEvent(
                smee_url=smee_url,
                headers=headers,
                body=body,
                raw_data=raw_data
            )
            
            # Log and display
            client.log_event(event)
            client.pretty_print_event(raw_data)
            console.print("-" * 50)
            
    except KeyboardInterrupt:
        console.print("\n[yellow]Stopped watching[/yellow]")


@app.command()
def forward(
    smee_url: str = typer.Argument(help="Smee.io channel URL"),
    target: str = typer.Option(
        "http://localhost:8000/webhook",
        help="Local webhook endpoint"
    ),
    log_file: Path = typer.Option(
        Path("telegram_webhooks.jsonl"),
        help="Log file for events"
    )
) -> None:
    """Forward Telegram webhooks from smee to local server."""
    client = SmeeClient(log_file)
    
    console.print(f"[bold green]Forwarding Telegram webhooks[/bold green]")
    console.print(f"From: {smee_url}")
    console.print(f"To: {target}")
    console.print(f"Logs: {log_file}")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")
    
    # Setup graceful shutdown
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    
    try:
        for raw_data in client.stream_events(smee_url):
            # Create event record
            headers, body = client.decode_event(raw_data)
            event = SmeeEvent(
                smee_url=smee_url,
                target_url=target,
                headers=headers,
                body=body,
                raw_data=raw_data
            )
            
            # Log event
            client.log_event(event)
            
            # Forward to local server
            success = client.forward_event(target, raw_data)
            
            # Display telegram info
            if "message" in body:
                msg = body["message"]
                chat_id = msg.get("chat", {}).get("id", "Unknown")
                text = msg.get("text", "No text")[:50]
                status = "✓" if success else "✗"
                console.print(f"{status} Chat {chat_id}: {text}")
            
    except KeyboardInterrupt:
        console.print("\n[yellow]Forwarding stopped[/yellow]")


@app.command()
def replay(
    target: str = typer.Argument(help="Target URL to replay to"),
    log_file: Path = typer.Argument(help="JSONL log file to replay"),
    limit: int = typer.Option(0, help="Limit number of events (0 = all)")
) -> None:
    """Replay logged webhook events to target server."""
    if not log_file.exists():
        console.print(f"[red]Log file not found: {log_file}[/red]")
        raise typer.Exit(1)
    
    client = SmeeClient()
    count = 0
    
    console.print(f"[bold blue]Replaying webhooks to:[/bold blue] {target}")
    console.print(f"[dim]From log: {log_file}[/dim]\n")
    
    try:
        with log_file.open(encoding="utf-8") as f:
            for line in f:
                if limit and count >= limit:
                    break
                    
                line = line.strip()
                if not line:
                    continue
                
                try:
                    event_data = json.loads(line)
                    raw_data = event_data.get("raw_data", "")
                    
                    if raw_data:
                        success = client.forward_event(target, raw_data)
                        count += 1
                        
                        status = "✓" if success else "✗"
                        timestamp = event_data.get("timestamp", "Unknown")
                        console.print(f"{status} Replayed event {count} from {timestamp}")
                        
                except json.JSONDecodeError:
                    continue
    
    except KeyboardInterrupt:
        console.print(f"\n[yellow]Replay stopped at event {count}[/yellow]")
    
    console.print(f"\n[green]Replayed {count} events[/green]")


@app.command()
def status(
    log_file: Path = typer.Option(
        Path("telegram_webhooks.jsonl"),
        help="Log file to analyze"
    )
) -> None:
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
    
    console.print(f"[bold]Telegram Webhook Statistics[/bold]")
    console.print(f"Total events: {len(events)}")
    console.print(f"Log file: {log_file}")
    
    # Show recent events
    recent = events[-5:] if len(events) >= 5 else events
    console.print(f"\n[bold]Recent Events:[/bold]")
    
    for event in recent:
        timestamp = event.get("timestamp", "Unknown")
        body = event.get("body", {})
        
        if "message" in body:
            msg = body["message"]
            chat_id = msg.get("chat", {}).get("id", "Unknown")
            text = msg.get("text", "No text")[:30]
            console.print(f"  {timestamp[:19]} | Chat {chat_id} | {text}")


@app.command()
def setup() -> None:
    """Show complete setup instructions for Telegram + Smee."""
    console.print("[bold green]Telegram Bot + Smee.io Setup Guide[/bold green]\n")
    
    console.print("[bold]1. Create Smee Channel:[/bold]")
    console.print("   • Go to https://smee.io")
    console.print("   • Click 'Start a new channel'")
    console.print("   • Copy URL (e.g., https://smee.io/abc123)\n")
    
    console.print("[bold]2. Configure Telegram Webhook:[/bold]")
    console.print("   curl -X POST 'https://api.telegram.org/bot<YOUR_TOKEN>/setWebhook' \\")
    console.print("     -H 'Content-Type: application/json' \\")
    console.print("     -d '{\"url\": \"https://smee.io/YOUR_CHANNEL_ID\"}'\n")
    
    console.print("[bold]3. Start Local Bot Server:[/bold]")
    console.print("   uv run telegram_launcher.py  # Runs on localhost:8000\n")
    
    console.print("[bold]4. Start Smee Forwarding:[/bold]")
    console.print("   uv run telegram_smee.py forward https://smee.io/YOUR_CHANNEL_ID\n")
    
    console.print("[bold]5. Test:[/bold]")
    console.print("   • Send message to your bot")
    console.print("   • Check console for forwarded webhooks")
    console.print("   • Verify bot responds appropriately\n")
    
    console.print("[dim]Note: Keep both server and smee forwarding running[/dim]")


@app.command()
def quick_start(
    smee_url: str = typer.Argument(help="Your smee.io channel URL"),
    bot_token: str = typer.Option(
        None, 
        help="Telegram bot token (or set TELEGRAM_TOKEN env var)"
    )
) -> None:
    """Quick setup: configure webhook and start forwarding."""
    import os
    
    # Get bot token
    token = bot_token or os.getenv("TELEGRAM_TOKEN")
    if not token:
        console.print("[red]Error: Bot token required[/red]")
        console.print("Set TELEGRAM_TOKEN env var or use --bot-token")
        raise typer.Exit(1)
    
    # Configure webhook
    console.print(f"[bold]Configuring Telegram webhook...[/bold]")
    try:
        webhook_response = requests.post(
            f"https://api.telegram.org/bot{token}/setWebhook",
            json={"url": smee_url},
            timeout=10
        )
        
        if webhook_response.status_code == 200:
            console.print("[green]✓ Webhook configured successfully[/green]")
        else:
            console.print(f"[red]✗ Webhook setup failed: {webhook_response.text}[/red]")
            raise typer.Exit(1)
            
    except requests.RequestException as e:
        console.print(f"[red]✗ Webhook request failed: {e}[/red]")
        raise typer.Exit(1)
    
    # Start forwarding
    console.print(f"[bold]Starting webhook forwarding...[/bold]")
    console.print(f"From: {smee_url}")
    console.print(f"To: http://localhost:8000/webhook")
    console.print("[dim]Press Ctrl+C to stop[/dim]\n")
    
    client = SmeeClient()
    signal.signal(signal.SIGINT, lambda *_: sys.exit(0))
    
    try:
        for raw_data in client.stream_events(smee_url):
            headers, body = client.decode_event(raw_data)
            
            # Log event
            event = SmeeEvent(
                smee_url=smee_url,
                target_url="http://localhost:8000/webhook",
                headers=headers,
                body=body,
                raw_data=raw_data
            )
            client.log_event(event)
            
            # Forward to bot
            success = client.forward_event("http://localhost:8000/webhook", raw_data)
            
            # Show status
            if "message" in body:
                msg = body["message"]
                chat_id = msg.get("chat", {}).get("id", "Unknown")
                text = msg.get("text", "No text")[:40]
                status = "✓" if success else "✗"
                console.print(f"{status} Forwarded | Chat {chat_id} | {text}")
            
    except KeyboardInterrupt:
        console.print("\n[yellow]Forwarding stopped[/yellow]")


if __name__ == "__main__":
    app()
