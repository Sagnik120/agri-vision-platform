"""
photo.py — photos inside the Kisan Saathi conversation.

  photo ─► validate bytes (same checks as /diagnoses)
        ─► router-only domain check (CLIP zero-shot, no expert run, nothing saved)
        ─► expected domain? (from the chat: "check my cow" -> livestock)
              mismatch  -> ask: "This looks like a leaf, but you wanted to check your animal" (photo kept 15 min)
              not farm  -> "This doesn't look like a crop or animal photo"
              match     -> full diagnosis pipeline (quality -> MoE experts -> gate -> cloud/RAG -> guardrails -> memory)
        ─► answer in the chat (Hindi/English) + diagnosis card; the result becomes context for follow-ups
"""

from __future__ import annotations

import secrets
import shutil
import time
from pathlib import Path

from src.api.config import PROJECT_ROOT, settings
from src.saathi import assistant, dialogue
from src.saathi.assistant import L

PENDING_DIR = PROJECT_ROOT / "var" / "saathi_pending"
PENDING_TTL_S = 15 * 60
KIND = {"crop": ("crop / leaf", "फसल / पत्ती"), "livestock": ("animal", "पशु"), "none": ("something else", "कुछ और")}


def _kind(d: str, lang: str) -> str:
    en, hi = KIND.get(d, KIND["none"])
    return hi if lang == "hi" else en


def _cleanup() -> None:
    if not PENDING_DIR.exists():
        return
    now = time.time()
    for f in PENDING_DIR.iterdir():
        if now - f.stat().st_mtime > PENDING_TTL_S:
            f.unlink(missing_ok=True)


def _reply(farm_id: str, session_id: str, user_text: str, answer: str, lang: str, *, status: str, card: dict | None = None,
           photo_actions: list[dict] | None = None, state_updates: dict | None = None, quick: list[str] | None = None) -> dict:
    st = dialogue.load(farm_id, session_id)
    st.update(state_updates or {})
    st["last"] = {"intent": "photo", "answer": answer, "quick_replies": quick or [], "card": card}
    dialogue.save(farm_id, session_id, st)
    assistant._save(farm_id, session_id, "user", user_text)
    assistant._save(farm_id, session_id, "assistant", answer, {"intent": "photo", "answered_by": f"photo:{status}", "card": card,
                                                               "quick_replies": quick or []})
    return {"session_id": session_id, "status": status, "answer": answer, "card": card, "photo_actions": photo_actions or [],
            "quick_replies": quick or [], "lang": lang, "intent": "photo", "answered_by": f"photo:{status}"}


def handle(farm_id: str, session_id: str, image_path: str, ext: str, lang: str, expected: str | None, note: str) -> dict:
    """image_path: a temp file owned by the caller (deleted by the caller unless we move it to pending)."""
    from src.zone1_edge.task_router import task_router
    _cleanup()
    st = dialogue.load(farm_id, session_id)
    expected = expected or st.get("expect_photo")
    det = task_router.detect_domain(image_path, mode=settings.expert_mode)
    detected = det["domain"]
    user_text = "📷 " + (note or L(lang, "Photo", "फोटो"))

    if detected == "none":
        return _reply(farm_id, session_id, user_text, L(
            lang, "This doesn't look like a crop or an animal photo, so I won't guess. Please send a clear photo of the "
                  "affected leaf or of the animal (in daylight).",
            "यह फसल या पशु की फोटो नहीं लगती, इसलिए मैं अंदाज़ा नहीं लगाऊँगा। कृपया खराब पत्ती या पशु की साफ़ फोटो (दिन की रोशनी में) भेजें।"),
            lang, status="not_farm", quick=[L(lang, "📷 Send a photo", "📷 फोटो भेजें")])

    if expected in ("crop", "livestock") and detected != expected:
        PENDING_DIR.mkdir(parents=True, exist_ok=True)
        token = secrets.token_hex(8)
        shutil.copyfile(image_path, PENDING_DIR / f"{farm_id[:8]}-{token}{ext}")
        answer = L(lang,
                   f"Wait — you wanted to check your {_kind(expected, lang)}, but this photo looks like a {_kind(detected, lang)}. "
                   f"Did you send the wrong photo? You can check this one as a {_kind(detected, lang)}, or send a photo of your "
                   f"{_kind(expected, lang)}.",
                   f"रुकिए — आप {_kind(expected, lang)} की जाँच करना चाहते थे, लेकिन यह फोटो {_kind(detected, lang)} की लगती है। "
                   f"क्या गलत फोटो चली गई? आप इसे {_kind(detected, lang)} के रूप में जाँच सकते हैं, या {_kind(expected, lang)} की फोटो भेजें।")
        actions = [{"label": L(lang, f"Check it as {_kind(detected, lang)}", f"{_kind(detected, lang)} के रूप में जाँचें"),
                    "choice": "use_detected"},
                   {"label": L(lang, f"I'll send a {_kind(expected, lang)} photo", f"मैं {_kind(expected, lang)} की फोटो भेजूँगा"),
                    "choice": "cancel"}]
        return _reply(farm_id, session_id, user_text, answer, lang, status="mismatch", photo_actions=actions,
                      state_updates={"pending_photo": {"token": token, "ext": ext, "detected": detected, "expected": expected,
                                                       "note": note}})

    return _diagnose(farm_id, session_id, image_path, ext, detected, lang, note, user_text)


def confirm(farm_id: str, session_id: str, choice: str, lang: str, user_text: str | None = None) -> dict:
    """choice: use_detected | cancel. user_text: the farmer's own words when they answered by typing/speaking."""
    st = dialogue.load(farm_id, session_id)
    pend = st.get("pending_photo")
    if not pend:
        return {"session_id": session_id, "status": "expired", "lang": lang, "photo_actions": [], "quick_replies": [],
                "answer": L(lang, "That photo has expired. Please send it again.", "वह फोटो पुरानी हो गई। कृपया फिर से भेजें।")}
    path = PENDING_DIR / f"{farm_id[:8]}-{pend['token']}{pend['ext']}"
    st["pending_photo"] = None
    dialogue.save(farm_id, session_id, st)
    if choice != "use_detected" or not path.exists():
        path.unlink(missing_ok=True)
        expected = pend["expected"]
        return _reply(farm_id, session_id, user_text or L(lang, "I'll send another photo", "मैं दूसरी फोटो भेजूँगा"),
                      L(lang, f"Okay — send a clear photo of your {_kind(expected, lang)} when ready.",
                        f"ठीक है — तैयार हों तो अपने {_kind(expected, lang)} की साफ़ फोटो भेजें।"),
                      lang, status="cancelled", state_updates={"expect_photo": expected},
                      quick=[L(lang, "📷 Send a photo", "📷 फोटो भेजें")])
    try:
        return _diagnose(farm_id, session_id, str(path), pend["ext"], pend["detected"], lang, pend.get("note") or "",
                         user_text or L(lang, f"Check it as {_kind(pend['detected'], lang)}", f"{_kind(pend['detected'], lang)} के रूप में जाँचें"))
    finally:
        path.unlink(missing_ok=True)


def actions_for(pend: dict, lang: str) -> list[dict]:
    d, e = pend["detected"], pend["expected"]
    return [{"label": L(lang, f"Check it as {_kind(d, lang)}", f"{_kind(d, lang)} के रूप में जाँचें"), "choice": "use_detected"},
            {"label": L(lang, f"I'll send a {_kind(e, lang)} photo", f"मैं {_kind(e, lang)} की फोटो भेजूँगा"), "choice": "cancel"}]


def explain_mismatch(farm_id: str, session_id: str, user_text: str, lang: str) -> dict:
    """The farmer asked to check the *expected* kind with a photo of the other kind: explain, keep the photo pending."""
    pend = dialogue.load(farm_id, session_id).get("pending_photo") or {}
    d, e = pend.get("detected", "crop"), pend.get("expected", "livestock")
    answer = L(lang, f"The photo you sent shows a {_kind(d, lang)}, so I can't check your {_kind(e, lang)} from it. "
                     f"Please send a photo of the {_kind(e, lang)} — or I can check this photo as a {_kind(d, lang)}.",
               f"आपकी भेजी फोटो में {_kind(d, lang)} दिख रही है, इसलिए उससे {_kind(e, lang)} की जाँच नहीं हो सकती। "
               f"कृपया {_kind(e, lang)} की फोटो भेजें — या मैं इसी फोटो को {_kind(d, lang)} के रूप में जाँच दूँ।")
    return _reply(farm_id, session_id, user_text, answer, lang, status="mismatch", photo_actions=actions_for(pend, lang))


def _diagnose(farm_id: str, session_id: str, image_path: str, ext: str, domain: str, lang: str, note: str, user_text: str) -> dict:
    from src.api import diagnosis_service, repository
    from src.saathi.assistant import farm_context
    ctx = farm_context(farm_id)
    region = (repository.get_profile(farm_id) or {}).get("region")
    result, rejected, error = None, None, None
    for ev in diagnosis_service.run(farm_id, image_path, ext, domain, note, None, region, None):
        if ev.get("type") == "result":
            result = ev["data"]
        elif ev.get("type") == "rejected":
            rejected = ev.get("reason")
        elif ev.get("type") == "error":
            error = ev.get("message")
    if rejected:
        return _reply(farm_id, session_id, user_text, L(
            lang, f"I can't read this photo well: {rejected}\nTips: hold the phone steady, use daylight, and fill the photo with the leaf or the affected part.",
            f"यह फोटो साफ़ नहीं है: {rejected}\nसुझाव: फोन स्थिर रखें, दिन की रोशनी में लें, और पत्ती या खराब हिस्सा पूरी फोटो में दिखे।"),
            lang, status="retake", state_updates={"expect_photo": domain}, quick=[L(lang, "📷 Send a photo", "📷 फोटो भेजें")])
    if not result:
        return _reply(farm_id, session_id, user_text, L(lang, f"Sorry, the check failed ({error or 'unknown error'}). Please try again.",
                                                        "माफ़ कीजिए, जाँच नहीं हो पाई। कृपया फिर कोशिश करें।"),
                      lang, status="error")
    answer = compose(result, lang, ctx)
    card = {"type": "diagnosis", "data": {k: result.get(k) for k in (
        "id", "domain", "condition", "certainty", "confidence", "route", "summary", "actions", "warning",
        "expert_consultation_recommended", "top_predictions")}}
    quick = [L(lang, "Is it serious?", "क्या यह गंभीर है?"), L(lang, "How to prevent it?", "इससे कैसे बचें?"),
             L(lang, "Vet / KVK helpline", "पशु डॉक्टर / KVK हेल्पलाइन")]
    return _reply(farm_id, session_id, user_text, answer, lang, status="diagnosed", card=card, quick=quick,
                  state_updates={"expect_photo": None, "last_diagnosis": {"condition": result.get("condition"),
                                                                           "domain": result.get("domain"), "id": result.get("id")}})


def compose(r: dict, lang: str, ctx: dict | None = None) -> str:
    cond = r.get("condition") or "Unknown"
    conf = round(100 * float(r.get("confidence") or 0))
    certainty = r.get("certainty")
    healthy = "healthy" in cond.lower()
    unsure = certainty == "insufficient_evidence" or cond.lower() == "unknown"
    summary = r.get("summary") or ""
    if summary.startswith("Error"):
        summary = ""
    actions = [a for a in (r.get("actions") or []) if a][:4]
    if lang == "hi":
        out = assistant.translate_many_hi([summary, *actions])
        summary, actions = out[0], out[1:]
    if unsure:
        head = L(lang, "I'm not sure what this is, so I won't guess.", "मुझे पक्का नहीं पता यह क्या है, इसलिए मैं अंदाज़ा नहीं लगाऊँगा।")
    elif healthy:
        head = L(lang, f"Good news — this looks healthy ({conf}% sure).", f"अच्छी खबर — यह स्वस्थ लगता है ({conf}% भरोसा)।")
    else:
        sure = {"confirmed": L(lang, "very likely", "काफ़ी पक्का"), "probable": L(lang, "probably", "शायद"),
                "possible": L(lang, "possibly", "संभवतः")}.get(certainty or "", L(lang, "possibly", "संभवतः"))
        head = L(lang, f"This is {sure} **{cond}** ({conf}% confidence).", f"यह {sure} **{cond}** है ({conf}% भरोसा)।")
    lines = [head]
    if summary:
        lines.append(summary)
    lines += [f"• {a}" for a in actions]
    if r.get("warning"):
        lines.append(f"⚠ {r['warning']}")
    if r.get("expert_consultation_recommended") or r.get("domain") == "livestock" and not healthy:
        lines.append(L(lang, "Please also show it to a veterinary officer / KVK — call 1962 (animal) or 1800-180-1551.",
                       "कृपया पशु-चिकित्सक / KVK को भी दिखाएं — 1962 (पशु) या 1800-180-1551 पर कॉल करें।"))
    lines.append(L(lang, f"Full report: History → check #{r.get('id')}.", f"पूरी रिपोर्ट: History → जाँच #{r.get('id')}।"))
    return "\n".join(lines)


def save_upload(data: bytes, ext: str, filename: str | None) -> tuple[str, Path]:
    """Temp copy that keeps the (sanitized) original name: the offline mock router reads it."""
    import re
    import tempfile
    stem = re.sub(r"[^A-Za-z0-9_-]", "_", Path(filename or "photo").stem)[:60] or "photo"
    tmp_dir = Path(tempfile.mkdtemp(prefix="saathi_"))
    p = tmp_dir / f"{stem}{ext}"
    p.write_bytes(data)
    return str(p), tmp_dir
