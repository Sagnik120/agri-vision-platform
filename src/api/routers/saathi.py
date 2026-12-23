"""Kisan Saathi chat endpoints."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from src.api import hardening
from src.api.security import current_farm_id
from src.saathi import assistant
from src.zone2_cloud.gemini import text_llm

router = APIRouter(prefix="/saathi", tags=["saathi"])


class ChatBody(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    session_id: str | None = Field(None, pattern=r"^[a-f0-9]{8,32}$")
    lang: Literal["en", "hi"] = "en"
    allow_web: bool = True


@router.post("/chat")
async def chat(body: ChatBody, farm_id: str = Depends(current_farm_id)) -> dict:
    if not hardening.SAATHI_PER_FARM.hit(farm_id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many messages in a minute. Please wait a moment.",
                            headers={"Retry-After": str(int(hardening.SAATHI_PER_FARM.retry_after(farm_id)) + 1)})
    return await run_in_threadpool(assistant.respond, farm_id, body.message, body.session_id, body.lang, body.allow_web)


@router.get("/sessions")
def sessions(farm_id: str = Depends(current_farm_id)) -> dict:
    return {"sessions": assistant.list_sessions(farm_id)}


@router.get("/sessions/{session_id}")
def session(session_id: str, farm_id: str = Depends(current_farm_id)) -> dict:
    return {"session_id": session_id, "messages": assistant.session_messages(farm_id, session_id)}


@router.get("/status")
def saathi_status() -> dict:
    import os
    return {"gemini": text_llm.gemini_ready(), "local_llm": bool(os.environ.get("LOCAL_LLM_URL")),
            "budget": text_llm.BUDGET.status(), "model": text_llm.chat_model()}
