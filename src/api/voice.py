"""Speech output and follow-up questions for the farmer voice assistant.

Speech is handled outside any LLM:
  * TTS  — Microsoft Edge neural voices via the free `edge-tts` package (no API key, no account).
           Hindi: hi-IN-SwaraNeural, English: en-IN-NeerjaNeural. Results are cached on disk.
  * STT  — done in the browser (Web Speech API, hi-IN / en-IN), so nothing is transcribed here.
  * Translation of answers — IndicTrans2 (src/api/translation.py), never the LLM.

The only LLM use is answering a farmer's free-form follow-up question (Gemini when configured);
without it the answer is the best matching passage of the offline knowledge base.
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import os
import re

from src.api import translation
from src.api.config import PROJECT_ROOT

logger = logging.getLogger(__name__)

VOICES = {
    "hi": os.environ.get("TTS_VOICE_HI", "hi-IN-SwaraNeural"),
    "en": os.environ.get("TTS_VOICE_EN", "en-IN-NeerjaNeural"),
}
# Hindi has a slower natural cadence; a touch slower overall helps first-time listeners.
_RATE = {"hi": "-6%", "en": "-4%"}
TTS_CACHE_DIR = PROJECT_ROOT / "results" / "tts_cache"
MAX_TTS_CHARS = 1500
TTS_TIMEOUT_S = float(os.environ.get("TTS_TIMEOUT_S", "12"))
_DEVANAGARI = re.compile(r"[ऀ-ॿ]")
# Doses must never come from a free-form answer (same rule as the advisory validator).
_DOSE_RE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:mg|ml|g|kg|l)\s*(?:/|per)\s*(?:kg|l|litre|liter|acre|ha)\b", re.I)


def tts_enabled() -> bool:
    return os.environ.get("TTS_ENABLED", "true").lower() in ("1", "true", "yes", "on")


def tts_available() -> bool:
    if not tts_enabled():
        return False
    try:
        import edge_tts  # noqa: F401
    except ImportError:
        return False
    return True


def detect_lang(text: str) -> str:
    """'hi' when a meaningful share of letters is Devanagari (guide §3.1), else 'en'."""
    letters = re.findall(r"\w", text)
    if letters and len(_DEVANAGARI.findall(text)) / len(letters) > 0.15:
        return "hi"
    return "en"


def clean_for_speech(text: str) -> str:
    """Drop markdown / citation tags the voice should not read out."""
    text = re.sub(r"\[(?:KB|H)-[^\]]*\]", "", text)
    text = re.sub(r"[*#_`>|]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()[:MAX_TTS_CHARS]


def cache_path(text: str, lang: str):
    key = hashlib.sha256(f"{VOICES[lang]}|{_RATE[lang]}|{text}".encode()).hexdigest()[:32]
    return TTS_CACHE_DIR / f"{key}.mp3"


async def synthesize(text: str, lang: str | None = None, communicate_cls=None) -> bytes:
    """MP3 bytes for `text`. Raises RuntimeError when the engine is unavailable or fails."""
    text = clean_for_speech(text)
    if not text:
        raise ValueError("Nothing to say.")
    lang = lang if lang in VOICES else detect_lang(text)
    path = cache_path(text, lang)
    if path.exists():
        return path.read_bytes()
    if communicate_cls is None:
        if not tts_available():
            raise RuntimeError("Neural voice is not available on this server.")
        import edge_tts

        communicate_cls = edge_tts.Communicate
    audio = bytearray()

    async def _collect():
        async for chunk in communicate_cls(text, VOICES[lang], rate=_RATE[lang]).stream():
            if chunk.get("type") == "audio":
                audio.extend(chunk["data"])

    try:
        # The speech service sometimes stalls; a stuck request would freeze the assistant.
        await asyncio.wait_for(_collect(), TTS_TIMEOUT_S)
    except Exception as e:  # noqa: BLE001 - network / service failure -> browser voice fallback
        raise RuntimeError(f"Voice service failed: {type(e).__name__}") from e
    if not audio:
        raise RuntimeError("Voice service returned no audio.")
    TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path.write_bytes(bytes(audio))
    return bytes(audio)


# ---------------------------------------------------------------------------
# Follow-up questions
# ---------------------------------------------------------------------------

def _gemini_ready() -> bool:
    key = os.environ.get("GEMINI_API_KEY", "")
    return os.environ.get("GEMINI_ENABLED", "false").lower() == "true" and bool(key) and key != "your_gemini_api_key_here"


def _kb_body(text: str) -> str:
    """A short spoken answer from a knowledge-base document: what it is + the first two actions."""
    desc = re.search(r"\*\*Description:\*\*\s*(.+)", text)
    section = re.search(r"##\s*Actions\s*\n((?:\s*[-*].+\n?)+)", text)
    actions = [re.sub(r"^\s*[-*]\s*", "", a).strip().rstrip(".") for a in section.group(1).splitlines() if a.strip()] if section else []
    parts = [desc.group(1).strip()] if desc else []
    if actions:
        parts.append("What you can do: " + ". ".join(actions[:2]) + ".")
    if not parts:  # unstructured document: first plain sentences
        lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.strip().startswith(("#", "---", "|"))]
        body = re.sub(r"[*_`]+", "", " ".join(ln for ln in lines if not re.match(r"^\w+:\s", ln)))
        parts = re.split(r"(?<=[.!?।])\s+", body)[:3]
    return " ".join(parts).strip()


def _kb_parts(doc: dict) -> list[str]:
    """Same KB answer as sentences from the offline advisory DB, whose sentences have hand-written
    Hindi in the web app — so a Hindi answer is possible even without machine translation."""
    from src.zone1_edge.knowledge.local_advisory import _load_db

    entry = _load_db().get(doc.get("condition") or "")
    if not entry:
        return []
    return [x for x in (entry.get("description"), entry.get("immediate_action"), entry.get("preventive_action")) if x]


def _ask_llm(question: str, docs: list[dict], context: dict | None, answer_lang: str = "en") -> str:
    from google import genai

    ctx = ""
    if context:
        ctx = (f"The farmer's last check found: {context.get('condition')} ({context.get('domain')}). "
               f"Advice given: {context.get('summary', '')}\n")
    snippets = "\n\n".join(f"[{d['doc_id']}] {d['text'][:1200]}" for d in docs)
    prompt = (
        "You are a careful agricultural extension assistant for small Indian farmers.\n"
        f"{ctx}Knowledge base excerpts:\n{snippets}\n\n"
        f"Farmer's question (may be in Hindi or English): {question}\n\n"
        + ("Answer in 2-4 short, simple sentences in HINDI (Devanagari script), as spoken in rural India, "
           if answer_lang == "hi" else "Answer in 2-4 short, simple ENGLISH sentences ")
        + "that will be read aloud. No markdown, no lists, "
        "no chemical doses or quantities, no citations in brackets. If unsure or if it is an emergency, "
        "tell them to contact their local KVK, agriculture officer or veterinarian."
    )
    from src.zone2_cloud.gemini.gemini_client import generate_content

    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    resp = generate_content(client, prompt)
    return (resp.text or "").strip()


def answer_question(question: str, lang: str = "en", context: dict | None = None,
                    llm=None, retrieve=None, translate=None) -> dict:
    """Answer a follow-up question. `llm`, `retrieve`, `translate` are injectable for tests."""
    question = question.strip()
    if retrieve is None:
        from src.zone2_cloud.rag.retriever import retrieve_docs

        retrieve = retrieve_docs
    query = f"{(context or {}).get('condition', '')} {question}".strip()
    try:
        docs = retrieve(query, k=3)
    except Exception as e:  # noqa: BLE001
        logger.warning("Retrieval failed for assistant question: %s", e)
        docs = []

    # Hindi: the LLM answers in English and IndicTrans2 translates. If the translator isn't
    # available, ask the LLM to answer in Hindi directly rather than leave the farmer with English.
    translator_ready = translate is not None or (lang == "hi" and translation.enabled() and translation._load())
    native_hi = lang == "hi" and not translator_ready

    answer, backend = "", "knowledge_base"
    if llm is not None or _gemini_ready():
        try:
            fn = llm or _ask_llm
            answer = fn(question, docs, context, answer_lang="hi") if native_hi else fn(question, docs, context)
            backend = "gemini"
        except Exception as e:  # noqa: BLE001 - fall back to the knowledge base
            logger.warning("Assistant LLM failed (%s); using knowledge base.", type(e).__name__)
            answer = ""
    if not answer:
        backend = "knowledge_base"
        answer = _kb_body(docs[0]["text"]) if docs else ""
    if not answer:
        answer = "I could not find this in my knowledge base. Please contact your local KVK or agriculture officer."
    answer = clean_for_speech(answer)
    if _DOSE_RE.search(answer):
        answer = _DOSE_RE.sub("the dose written on the product label", answer)

    result = {
        "answer": answer,
        "lang": "en",
        "backend": backend,
        "sources": [d.get("doc_id") for d in docs if d.get("doc_id")],
        "translated": False,
    }
    if detect_lang(answer) == "hi":  # LLM answered in Hindi directly
        result["lang"] = "hi"
    elif lang == "hi":
        out = (translate or translation.translate_many)([answer]) if translator_ready else None
        if out:
            result.update(answer=out[0], lang="hi", translated=True, answer_en=answer)
        elif backend == "knowledge_base" and docs:
            # The web app swaps these for its hand-written Hindi when every sentence is known.
            result["answer_parts"] = _kb_parts(docs[0])
    return result
