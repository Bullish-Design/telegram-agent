import json
import types
import tg_llm_bot.app as appmod
from tg_llm_bot.app import create_app
from tg_llm_bot import config
from tg_llm_bot.llm import call_structured as real_call_structured
from pydantic import BaseModel
from fastapi.testclient import TestClient


class StubModel(BaseModel):
    text: str


async def stub_call_structured(provider, model, prompt, response_model):
    return StubModel(text="stubbed")


def test_webhook_roundtrip(monkeypatch):
    # force settings for test
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.setenv("HASHTAGS_WATCH", "#faq")
    monkeypatch.setenv("ALLOWED_CHAT_IDS", "")
    monkeypatch.setenv("BOT_DB_URL", "sqlite:///./test.db")

    # stub send_message to avoid network
    async def stub_send(api_base, chat_id, text, reply_to_message_id=None):
        return {"ok": True, "text": text}

    monkeypatch.setattr("tg_llm_bot.telegram.send_message", stub_send)

    # stub LLM call
    monkeypatch.setattr("tg_llm_bot.llm.call_structured", stub_call_structured)

    app = create_app()
    client = TestClient(app)

    payload = {
        "update_id": 1,
        "message": {
            "message_id": 10,
            "date": 1700000000,
            "chat": {"id": 42, "type": "private"},
            "text": "Hello #faq",
            "from": {"id": 7, "username": "alice"},
        },
    }
    r = client.post("/webhook", data=json.dumps(payload))
    assert r.status_code == 200
    assert r.json()["ok"] is True
