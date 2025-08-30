from __future__ import annotations
from pathlib import Path
from typing import Dict, Set, List, Optional
from pydantic import BaseModel, Field, SecretStr, AliasChoices, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
import json
import os


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False
    )

    telegram_bot_token: SecretStr = Field(
        validation_alias=AliasChoices("TELEGRAM_BOT_TOKEN", "telegram_token")
    )
    bot_db_url: str = Field(
        default="sqlite:///./messages.db", validation_alias="BOT_DB_URL"
    )

    llm_provider: str = Field(default="openai", validation_alias="LLM_PROVIDER")
    llm_model: str = Field(default="gpt-5-mini", validation_alias="LLM_MODEL")

    templates_dir: Path = Field(
        default=Path("./templates"), validation_alias="TEMPLATES_DIR"
    )

    allowed_chat_ids: Optional[Set[int]] = Field(
        default=None,
        validation_alias="ALLOWED_CHAT_IDS",
        description="CSV of chat ids; None => allow all",
    )

    hashtags_watch: Optional[List[str]] = Field(
        default=None,
        validation_alias="HASHTAGS_WATCH",
        description="CSV (with or without leading #) of hashtags to act on; None => all tags",
    )

    concurrency_limit: int = Field(
        default=5, validation_alias="CONCURRENCY_LIMIT", ge=1
    )

    tag_model_paths: Dict[str, str] = Field(
        default_factory=dict,
        validation_alias="TAG_MODEL_PATHS",
        description='JSON object: {"faq": "agents.templates.faq.models:ResponseModel"}',
    )

    @model_validator(mode="after")
    def _normalize(self) -> "Settings":
        # ALLOWED_CHAT_IDS
        raw_ids = os.getenv("ALLOWED_CHAT_IDS", "").strip()
        if raw_ids:
            self.allowed_chat_ids = {
                int(x.strip()) for x in raw_ids.split(",") if x.strip()
            }
        # HASHTAGS_WATCH
        raw_tags = os.getenv("HASHTAGS_WATCH", "").strip()
        if raw_tags:
            cleaned = []
            for x in raw_tags.split(","):
                x = x.strip()
                if not x:
                    continue
                cleaned.append(x[1:] if x.startswith("#") else x)
            self.hashtags_watch = cleaned or None
        # TAG_MODEL_PATHS
        raw_map = os.getenv("TAG_MODEL_PATHS", "").strip()
        if raw_map:
            self.tag_model_paths = json.loads(raw_map)
        return self


settings = Settings()
