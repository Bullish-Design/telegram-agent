from __future__ import annotations
import httpx
from typing import Optional


async def send_message(
    api_base: str, chat_id: int, text: str, reply_to_message_id: Optional[int] = None
) -> dict:
    payload = {"chat_id": chat_id, "text": text}
    if reply_to_message_id is not None:
        payload["reply_to_message_id"] = reply_to_message_id
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(f"{api_base}/sendMessage", json=payload)
        resp.raise_for_status()
        return resp.json()


async def set_webhook(api_base: str, url: str) -> dict:
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.post(f"{api_base}/setWebhook", json={"url": url})
        resp.raise_for_status()
        return resp.json()
