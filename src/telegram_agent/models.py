from __future__ import annotations
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field as PField

from sqlmodel import SQLModel, Field

# --- Telegram Update Models (pure Pydantic) ---


class Chat(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: int
    type: Optional[str] = None
    title: Optional[str] = None


class FromUser(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: Optional[int] = None
    is_bot: Optional[bool] = None
    first_name: Optional[str] = None
    username: Optional[str] = None


class Message(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="ignore")
    message_id: int
    date: int
    chat: Chat
    text: Optional[str] = None
    from_: Optional[FromUser] = PField(default=None, alias="from")


class Update(BaseModel):
    model_config = ConfigDict(extra="ignore")
    update_id: int
    message: Optional[Message] = None
    edited_message: Optional[Message] = None


# --- DB Model (SQLModel uses Pydantic for validation) ---


class MessageLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    telegram_message_id: Optional[int] = None
    chat_id: int
    chat_title: Optional[str] = None
    from_user: Optional[str] = None
    text: Optional[str] = None
    date: Optional[datetime] = None
    raw: Optional[str] = None
