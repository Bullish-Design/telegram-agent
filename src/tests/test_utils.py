from tg_llm_bot.utils import parse_hashtags, resolve_response_model
from pydantic import BaseModel


def test_parse_hashtags_basic():
    assert parse_hashtags("hi #faq and #help and #faq") == ["faq", "help"]


def test_resolve_response_model_fallback():
    M = resolve_response_model("foo", {})
    assert issubclass(M, BaseModel)
    obj = M(text="ok")
    assert obj.text == "ok"
