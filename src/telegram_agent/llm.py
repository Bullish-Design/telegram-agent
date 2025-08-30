from __future__ import annotations
import asyncio
from typing import Type
from pydantic import BaseModel
from agents.core.llm_runner import LLMRunner  # your library, assumed available


async def call_structured(
    provider: str, model: str, prompt: str, response_model: Type[BaseModel]
) -> BaseModel:
    """
    LLMRunner.call_structured is sync; run in a thread to keep the event loop snappy.
    """
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(
        None, LLMRunner.call_structured, provider, model, prompt, response_model
    )
