"""Farmer voice assistant + regional alerts endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel, Field

from src.api import alerts, diagnosis_service, repository, translation, voice
from src.api.security import current_farm_id

router = APIRouter(tags=["assistant"])


class SpeakBody(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    lang: str | None = None


class AskBody(BaseModel):
    question: str = Field(min_length=2, max_length=500)
    lang: str = "en"
    diagnosis_id: int | None = None


@router.get("/voice/status")
def voice_status() -> dict:
    return {
        "tts": voice.tts_available(),
        "voices": voice.VOICES,
        "translation": translation.status()["loaded"],
        "llm": voice._gemini_ready(),
    }


@router.post("/voice/tts")
async def speak(body: SpeakBody, _: str = Depends(current_farm_id)) -> Response:
    """Neural speech (MP3). 503 means the browser should use its own voice instead."""
    try:
        audio = await voice.synthesize(body.text, body.lang)
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(e)) from e
    except RuntimeError as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(e)) from e
    return Response(audio, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=86400"})


@router.post("/assistant/ask")
async def ask(body: AskBody, farm_id: str = Depends(current_farm_id)) -> dict:
    context = None
    if body.diagnosis_id is not None:
        d = diagnosis_service.load_detail(farm_id, body.diagnosis_id)
        if d:
            context = {"condition": d.get("condition"), "domain": d.get("domain"), "summary": d.get("summary", "")}
    lang = "hi" if body.lang == "hi" else "en"
    return await run_in_threadpool(voice.answer_question, body.question, lang, context)


@router.get("/alerts")
def farmer_alerts(farm_id: str = Depends(current_farm_id)) -> dict:
    region = (repository.get_profile(farm_id) or {}).get("region")
    return alerts.farmer_alerts(region)
