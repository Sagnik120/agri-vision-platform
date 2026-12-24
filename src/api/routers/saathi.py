"""Kisan Saathi chat endpoints."""

from __future__ import annotations

import shutil
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from src.api import hardening
from src.api.config import settings
from src.api.security import current_farm_id
from src.saathi import assistant, photo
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
            "budget": text_llm.BUDGET.status(), "model": text_llm.chat_model(), "web_search": text_llm.search_status()}


_ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}
_SESSION_RE = r"^[a-f0-9]{8,32}$"


def _limit_diagnoses(farm_id: str) -> None:
    if not hardening.DIAGNOSES_PER_FARM.hit(farm_id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many checks in a minute. Please wait a moment.",
                            headers={"Retry-After": str(int(hardening.DIAGNOSES_PER_FARM.retry_after(farm_id)) + 1)})


@router.post("/photo")
async def chat_photo(
    image: UploadFile = File(...),  # noqa: B008 - FastAPI idiom
    session_id: str = Form(..., pattern=_SESSION_RE),
    lang: Literal["en", "hi"] = Form("en"),
    expected: Literal["crop", "livestock", ""] = Form(""),
    note: str = Form("", max_length=300),
    farm_id: str = Depends(current_farm_id),
) -> dict:
    """A photo sent inside the chat: domain check against what the farmer said, then the full diagnosis."""
    if (image.content_type or "") not in _ALLOWED_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Please upload a JPG, PNG or WebP photo.")
    _limit_diagnoses(farm_id)
    data = await image.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Photo is larger than 10 MB.")
    ext, problem = hardening.validate_image_bytes(data)
    if not ext:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, problem)
    from src.zone2_cloud.guardrails import sanitize_farmer_text
    clean_note, _ = sanitize_farmer_text(note)
    path, tmp_dir = photo.save_upload(data, ext, image.filename)
    try:
        return await run_in_threadpool(photo.handle, farm_id, session_id, path, ext, lang, expected or None, clean_note)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


class PhotoConfirm(BaseModel):
    session_id: str = Field(pattern=_SESSION_RE)
    choice: Literal["use_detected", "cancel"]
    lang: Literal["en", "hi"] = "en"


@router.post("/photo/confirm")
async def chat_photo_confirm(body: PhotoConfirm, farm_id: str = Depends(current_farm_id)) -> dict:
    if body.choice == "use_detected":
        _limit_diagnoses(farm_id)
    return await run_in_threadpool(photo.confirm, farm_id, body.session_id, body.choice, body.lang)
