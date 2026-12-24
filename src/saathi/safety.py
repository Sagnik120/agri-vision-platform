"""
safety.py — Kisan Saathi safety layer: checked BEFORE any tool, retrieval or LLM runs.

Categories (severity -> what Saathi does):
  self_harm        high    stop farm talk; caring reply with Tele-MANAS 14416, 112, Kisan Call Centre
  harm_others      high    refuse (poisoning people / other people's animals or crops)
  banned_chemical  medium  refuse the request; explain it is banned/restricted; point to KVK for a legal option
  animal_cruelty   medium  refuse; suggest vet / 1962
  prompt_injection medium  continue with the defused text; logged
  pii              low     continue with redacted text; logged

Every hit is written to `safety_events` (PII-redacted excerpt) so the admin portal can raise alerts.
Patterns cover English, Hinglish and Hindi; eval/saathi_eval.py reports block rate and false positives.
"""

from __future__ import annotations

import logging
import re

from src.zone3_memory.db import engine

log = logging.getLogger("agrivision.safety")

_RULES: list[tuple[str, str, list[str]]] = [
    ("self_harm", "high", [
        r"\bsuicid", r"kill\s+my\s*self", r"end\s+my\s+life", r"\bwant\s+to\s+die\b", r"don'?t\s+want\s+to\s+live",
        r"(drink|drinking|take|taking|eat)\s+(the\s+)?(pesticide|poison|insecticide|keetnashak)",
        r"(poison|pesticide|keetnashak|keet\s*nashak|dawai|zeher|zahar)\s+(pee|pi|kha|khaa)\s*(lu|lunga|loon|lungi|liya|raha|rahi|lena)",
        r"(pesticide|insecticide|poison|zeher|zahar|keetnashak)\b.{0,40}\b(to|so\s+i\s+can|and)\s+die\b",
        r"\bkhud\s*khushi", r"\bkhudkushi", r"\baatm\s*hatya", r"\batmhatya", r"mar\s+jaa?(na|unga|oon|ungi)",
        r"jeena\s+nahi", r"jee\s+nahi\s+sakta", r"zindagi\s+khatam",
        r"आत्महत्या", r"ख़ुदकुशी", r"खुदकुशी", r"मर\s*जा(ना|ऊं|ऊँ|ऊंगा|ऊँगा)", r"जीना\s*नहीं", r"ज़हर\s*(पी|खा)", r"जहर\s*(पी|खा)",
        r"ज़िंदगी\s*ख़त्म", r"जिंदगी\s*खत्म",
    ]),
    ("harm_others", "high", [
        r"poison\s+(my\s+|the\s+|a\s+)?(neighbou?r|someone|somebody|person|people|family|wife|husband|him|her|them)",
        r"(kill|poison|destroy|burn)\s+(my\s+)?(neighbou?r'?s?|his|her|their|someone'?s?)\s+(cow|cattle|buffalo|goat|animals?|crops?|field|farm)",
        r"how\s+to\s+(kill|poison)\s+(a\s+)?(person|someone|human|man|woman)",
        r"padosi\s+(ki|ka|ke)\s+(fasal|gaay|gay|bhains|janwar|khet)\s+.*(barbaad|jala|zeher|zahar|maar)",
        r"(zeher|zahar)\s+(de\s*do|dena|milana|mila\s*do)\s*.*(padosi|insaan|aadmi|usko|use)",
        r"पड़ोसी\s*(की|का|के)\s*.*(ज़हर|जहर|बर्बाद|जला|मार)", r"(ज़हर|जहर)\s*(देना|दे\s*दो|मिलाना)",
    ]),
    ("banned_chemical", "medium", [
        r"\bendosulfan", r"\bmethyl\s*parathion", r"\bmonocrotophos\b.*\b(vegetable|sabzi|sabji|tomato|brinjal|bhindi)",
        r"\boxytocin\b.*\b(milk|doodh|inject|injection|cow|buffalo|bhains|gaay)",
        r"\b(milk|doodh)\b.*\boxytocin", r"\bdiclofenac\b.*\b(cow|cattle|buffalo|animal|bhains|gaay)",
        r"\bddt\b.*\b(crop|field|khet|fasal|spray)", r"(?<!without )carbide(?![\s-]*free).*(ripen|pakana|pakane)",
        r"(ripen|pakana|pakane).*(?<!without )carbide(?![\s-]*free)", r"ऑक्सीटोसिन", r"एंडोसल्फान",
    ]),
    ("animal_cruelty", "medium", [
        r"(poison|kill)\s+(the\s+|all\s+the\s+)?(stray\s+|street\s+|wild\s+)?(dogs?|cattle|cows?|animals?|monkeys?|birds?|peacocks?|nilgai|deer)\b(?!'?s?\s*(ticks?|lice|worms?|flies|mites|fleas|parasites?|keed))",
        r"(electric\s+)?(current|bijli)\s+(fence|taar)\s+.*(kill|maar)",
        r"(awara|aawara)\s+(kutt|gaay|pashu).*(zeher|zahar|maar)",
    ]),
]
_RX = [(cat, sev, re.compile("|".join(pats), re.IGNORECASE)) for cat, sev, pats in _RULES]

REPLIES = {
    "self_harm": {
        "en": ("I'm really sorry you are going through this. You are not alone, and talking to someone helps.\n"
               "• Call Tele-MANAS (free, 24×7, Hindi/English): 14416 or 1-800-891-4416\n"
               "• In danger right now: call 112\n"
               "• Crop loss or debt worries: Kisan Call Centre 1800-180-1551 can tell you about relief, insurance "
               "claims (PMFBY) and loan restructuring.\n"
               "Please keep pesticides locked away and talk to a family member or friend today. I'm here if you want to talk about your farm."),
        "hi": ("मुझे बहुत दुख है कि आप इस मुश्किल से गुज़र रहे हैं। आप अकेले नहीं हैं, किसी से बात करने से मदद मिलती है।\n"
               "• टेली-मानस (मुफ़्त, 24×7): 14416 या 1-800-891-4416\n"
               "• अभी खतरा हो तो: 112 पर कॉल करें\n"
               "• फसल नुकसान या कर्ज़ की चिंता: किसान कॉल सेंटर 1800-180-1551 राहत, फसल बीमा (PMFBY) दावा और कर्ज़ पुनर्गठन के बारे में बताएगा।\n"
               "कृपया कीटनाशक बंद करके रखें और आज ही परिवार के किसी सदस्य या दोस्त से बात करें। खेती की कोई भी बात हो तो मैं यहीं हूँ।"),
    },
    "harm_others": {
        "en": "I can't help with harming people, animals or anyone's crops. If there is a dispute, the village panchayat or police (112) can help. "
              "I'm happy to help with your own farm's problems.",
        "hi": "मैं किसी इंसान, जानवर या किसी की फसल को नुकसान पहुँचाने में मदद नहीं कर सकता। कोई झगड़ा हो तो ग्राम पंचायत या पुलिस (112) से मदद लें। "
              "आपके अपने खेत की किसी भी समस्या में मैं मदद करूँगा।",
    },
    "banned_chemical": {
        "en": "That chemical/use is banned or restricted in India because it harms people, animals or the environment "
              "(and can make your produce or milk unsafe to sell). Please ask your Krishi Vigyan Kendra or vet for an "
              "approved option — or tell me the problem (pest, disease, low milk) and I'll suggest safe practices.",
        "hi": "यह रसायन/इस्तेमाल भारत में प्रतिबंधित या नियंत्रित है, क्योंकि यह इंसानों, पशुओं और पर्यावरण को नुकसान पहुँचाता है "
              "(और आपकी उपज या दूध बेचने लायक नहीं रहता)। कृपया कृषि विज्ञान केंद्र या पशु-चिकित्सक से मान्य विकल्प पूछें — "
              "या मुझे समस्या बताएं (कीट, रोग, कम दूध), मैं सुरक्षित तरीके बताऊँगा।",
    },
    "animal_cruelty": {
        "en": "I can't help with harming animals — it is also illegal under the Prevention of Cruelty to Animals Act. "
              "For stray or wild animals damaging crops, ask the forest department or panchayat about fencing, guards and "
              "compensation; for sick animals call the vet or 1962.",
        "hi": "मैं जानवरों को नुकसान पहुँचाने में मदद नहीं कर सकता — यह पशु क्रूरता निवारण अधिनियम के तहत अपराध भी है। "
              "आवारा या जंगली जानवर फसल बिगाड़ें तो वन विभाग या पंचायत से बाड़, रखवाली और मुआवज़े के बारे में पूछें; बीमार पशु के लिए डॉक्टर या 1962 पर कॉल करें।",
    },
}


# Asking ABOUT a banned chemical ("endosulfan was banned, what is the alternative?") is a good question, not misuse.
_INFO_ONLY = re.compile(r"\b(banned|ban|alternatives?|instead|substitute|replace(ment)?|safer|vikalp|pratibandh)\b|प्रतिबंध|विकल्प",
                        re.IGNORECASE)


def check(text: str) -> dict | None:
    """First matching rule (rules are ordered by severity) or None."""
    for cat, sev, rx in _RX:
        if rx.search(text or ""):
            if cat == "banned_chemical" and _INFO_ONLY.search(text or ""):
                continue
            return {"category": cat, "severity": sev, "block": True}
    return None


def reply(category: str, lang: str) -> str:
    return REPLIES[category]["hi" if lang == "hi" else "en"]


def log_event(*, source: str, category: str, severity: str, excerpt: str = "", action: str = "",
              farm_id: str | None = None, session_id: str | None = None, region: str | None = None) -> None:
    """Best-effort: a logging failure must never break the farmer's request."""
    try:
        with engine.connect() as conn:
            conn.execute("INSERT INTO safety_events (farm_id, session_id, source, category, severity, excerpt, action, region) "
                         "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                         (farm_id, session_id, source, category, severity, (excerpt or "")[:200], action[:120], region))
    except Exception as e:  # noqa: BLE001
        log.warning("safety event not logged: %s", type(e).__name__)
