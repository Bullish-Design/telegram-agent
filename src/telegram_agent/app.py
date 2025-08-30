from __future__ import annotations
import asyncio
from datetime import datetime
from typing import Dict, Any, List

from fastapi import FastAPI, BackgroundTasks, Request
from sqlmodel import SQLModel, Session, create_engine

from pydantic import BaseModel

from .config import settings, Settings
from .models import Update, MessageLog
from .telegram import send_message, set_webhook
from .utils import parse_hashtags, build_prompt, resolve_response_model
from .llm import call_structured


def _engine():
    return create_engine(settings.bot_db_url, echo=False)


def _log_to_db(engine, msg: BaseModel, raw_json: str) -> None:
    with Session(engine) as session:
        entry = MessageLog(
            telegram_message_id=msg.message_id,
            chat_id=msg.chat.id,
            chat_title=msg.chat.title,
            from_user=(msg.from_.username or msg.from_.first_name)
            if msg.from_
            else None,
            text=msg.text,
            date=datetime.fromtimestamp(msg.date) if msg.date else None,
            raw=raw_json,
        )
        session.add(entry)
        session.commit()


def _is_target_chat(chat_id: int) -> bool:
    return (settings.allowed_chat_ids is None) or (chat_id in settings.allowed_chat_ids)


async def _process_hashtag(tag: str, msg, api_base: str) -> None:
    variables: Dict[str, Any] = {
        "text": msg.text or "",
        "chat_id": msg.chat.id,
        "chat_title": msg.chat.title,
        "from_username": (msg.from_.username if msg.from_ else None),
        "hashtag": tag,
    }
    prompt = build_prompt(tag, variables, settings.templates_dir)
    RespModel = resolve_response_model(tag, settings.tag_model_paths)

    parsed = await call_structured(
        settings.llm_provider, settings.llm_model, prompt, RespModel
    )

    # Prefer common text-like fields; otherwise send JSON
    out = None
    if hasattr(parsed, "text") and getattr(parsed, "text"):
        out = parsed.text
    elif hasattr(parsed, "reply") and getattr(parsed, "reply"):
        out = parsed.reply
    else:
        out = parsed.model_dump_json(indent=2, ensure_ascii=False)  # pydantic v2

    await send_message(
        api_base, msg.chat.id, f"[#{tag}] {out}", reply_to_message_id=msg.message_id
    )


def create_app(_: Settings | None = None) -> FastAPI:
    SQLModel.metadata.create_all(_engine())
    app = FastAPI()
    api_base = (
        f"https://api.telegram.org/bot{settings.telegram_bot_token.get_secret_value()}"
    )

    @app.post("/webhook")
    async def telegram_webhook(request: Request, background: BackgroundTasks):
        raw = await request.body()
        payload = await request.json()
        update = Update.model_validate(payload)

        msg = update.message or update.edited_message
        if not msg:
            return {"ok": True}

        # log (thread) to keep the handler lightweight
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None, _log_to_db, _engine(), msg, raw.decode(errors="ignore")
        )

        if not _is_target_chat(msg.chat.id):
            return {"ok": True}

        tags = parse_hashtags(msg.text)
        if settings.hashtags_watch:
            tags = [t for t in tags if t in settings.hashtags_watch]
        if not tags:
            return {"ok": True}

        sem = asyncio.Semaphore(settings.concurrency_limit)

        async def wrapped(tag: str):
            async with sem:
                await _process_hashtag(tag, msg, api_base)

        await asyncio.gather(*(wrapped(t) for t in tags))
        return {"ok": True}

    @app.get("/set_webhook")
    async def set_webhook_route(url: str):
        return await set_webhook(api_base, url)

    return app
