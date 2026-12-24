"""
dialogue.py — conversation skills that make Kisan Saathi behave like a helper, not a menu.

  * meta requests   "repeat", "I didn't understand", "what can you do", "thanks", "speak Hindi"
  * yes / no        answers to Saathi's own question ("Shall I start tracking wheat?")
  * slot filling    Saathi asks for a missing detail (which crop? which place?) and remembers the question,
                    so the next message ("gehun", "Agra") completes it — or is treated as a new question
  * follow-ups      "and in Punjab?", "what about tomato?", "aur aloo?" reuse the previous intent
  * expected photo  "I want to check my cow" -> the next photo should be an animal (mismatch is caught)

State is one JSON row per (farm, session) in `chat_state`, so it survives restarts and works across workers.
"""

from __future__ import annotations

import json
import re

from src.saathi import intents
from src.zone3_memory.db import engine

META_PATTERNS: dict[str, list[str]] = {
    "repeat": [r"\brepeat\b", r"say (it |that )?again", r"once more", r"\bphir\s*se\b", r"\bdobara\b", r"\bdubara\b",
               r"fir se (bolo|batao|bataiye|boliye)", r"दोबारा", r"फिर से", r"repeat the options?", r"options? (again|dobara)"],
    "clarify": [r"(didn'?t|did not|don'?t|do not|not able to) (understand|get)", r"\bconfus", r"not clear", r"unclear",
                r"explain (it |that |again|simply|in simple)", r"simple (words|language)", r"\bsamajh\s*(nahi|nhi|na)\b",
                r"samjha\s*(nahi|nhi|do|dijiye|o)", r"aasan (shabd|bhasha)", r"समझ\s*नहीं", r"समझाइए", r"समझाओ", r"आसान\s*भाषा",
                r"what do you mean", r"matlab\s*(kya|samjha)", r"मतलब"],
    "help": [r"what can you do", r"what do you do", r"how (can|do) you help", r"\b(show|tell|give)( me)? (the )?options",
             r"\bhelp\b", r"\bmenu\b", r"kya kya kar", r"kya madad", r"aap kya kar", r"मदद", r"आप क्या कर", r"क्या-क्या",
             r"what (are|were) (the|my) options"],
    "thanks": [r"^\s*(thanks?|thank you|thx|ok(ay)? thanks?|dhanyavaa?d|shukriya|bahut accha|great|nice)[\s!.]*$",
               r"धन्यवाद", r"शुक्रिया"],
    "bye": [r"^\s*(bye|goodbye|good night|alvida|phir milenge|chalo bye)[\s!.]*$", r"अलविदा"],
    "lang_hi": [r"(speak|talk|reply|answer|bolo|baat karo|batao|likho)\s+(in\s+)?hindi", r"hindi\s+(me|mein|main)\s+(bolo|batao|baat|samjhao|likho)",
                r"हिंदी\s*में"],
    "lang_en": [r"(speak|talk|reply|answer)\s+(in\s+)?english", r"english\s+(me|mein|main)\s+(bolo|batao|baat)", r"अंग्रेज़ी\s*में", r"इंग्लिश\s*में"],
}
_META_RX = {k: re.compile("|".join(v), re.IGNORECASE) for k, v in META_PATTERNS.items()}
_YES = re.compile(r"^\s*(yes|yeah|yep|sure|ok(ay)?|please do|do it|haa?n?( ji)?|ha+|ji|jee|theek hai|thik hai|kar do|bilkul|zaroor|हाँ|हां|जी|ठीक है|कर दो)[\s!.]*$", re.IGNORECASE)
_NO = re.compile(r"^\s*(no|nope|not now|later|cancel|nahi|nahin|na|mat karo|rehne do|नहीं|ना|रहने दो)[\s!.]*$", re.IGNORECASE)

ANIMAL_WORDS = re.compile(r"\b(cows?|cattle|buffalo(es)?|goats?|sheep|calf|calves|bull|ox|animals?|pashu|gaa?y|bhains|bakri|"
                          r"murgi|hens?|chickens?|poultry|udder|than)\b|गाय|भैंस|बकरी|पशु|मुर्गी|बछड़", re.IGNORECASE)
PLANT_WORDS = re.compile(r"\b(leaf|leaves|plant|crop|fasal|patta|patti|pattiyan|stem|fruit|tree|ped|paudha|paudhe)\b|"
                         r"पत्ती|पत्ते|पौध|फसल|तना", re.IGNORECASE)
PHOTO_REQUEST = re.compile(r"\b(check|diagnose|scan|test|examine|jaanch|janch|dikhana|dikhao)\b|photo|picture|image|tasveer|"
                           r"फोटो|तस्वीर|जांच|जाँच", re.IGNORECASE)
_FOLLOW_UP = re.compile(r"^\s*(and|what about|how about|aur|or|और|तो)\b", re.IGNORECASE)

TOOL_INTENTS = ("market", "weather", "planning", "schemes", "livestock_care")


def detect_meta(text: str) -> str | None:
    t = text or ""
    for key in ("lang_hi", "lang_en", "repeat", "clarify", "thanks", "bye", "help"):
        if _META_RX[key].search(t):
            # "help with wheat rust" is a farm question, not a request for the menu.
            if key == "help" and (intents.detect_crop(t) or len(t.split()) > 6):
                continue
            return key
    return None


def yes_no(text: str) -> str | None:
    if _YES.match(text or ""):
        return "yes"
    if _NO.match(text or ""):
        return "no"
    return None


def photo_domain(text: str) -> str | None:
    """Which kind of photo the farmer is talking about, if any."""
    a, p = bool(ANIMAL_WORDS.search(text or "")), bool(PLANT_WORDS.search(text or "") or intents.detect_crop(text or ""))
    if a and not p:
        return "livestock"
    if p and not a:
        return "crop"
    return None


def wants_photo_check(text: str) -> bool:
    return bool(PHOTO_REQUEST.search(text or "")) and photo_domain(text) is not None


def is_follow_up(text: str) -> bool:
    """Short message that only swaps an entity: "and in Punjab?", "what about tomato", "aur aloo"."""
    words = (text or "").split()
    return bool(words) and len(words) <= 6 and (bool(_FOLLOW_UP.match(text)) or len(words) <= 2)


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------

def load(farm_id: str, session_id: str) -> dict:
    with engine.connect() as conn:
        row = conn.execute("SELECT state_json FROM chat_state WHERE farm_id = ? AND session_id = ?",
                           (farm_id, session_id)).fetchone()
    return json.loads(row[0]) if row else {}


def save(farm_id: str, session_id: str, state: dict) -> None:
    blob = json.dumps(state, ensure_ascii=False, default=str)[:20000]
    with engine.connect() as conn:
        conn.execute("INSERT INTO chat_state (farm_id, session_id, state_json) VALUES (?, ?, ?) "
                     "ON CONFLICT (farm_id, session_id) DO UPDATE SET state_json = excluded.state_json", (farm_id, session_id, blob))
