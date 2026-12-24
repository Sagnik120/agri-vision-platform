"""
intents.py — fast, offline, explainable intent router for Kisan Saathi (English / Hindi / Hinglish).

Why rules and not an LLM call per message: it is free, ~0.1 ms, works offline, and is measured on a
labelled set (eval/saathi_eval.py). The LLM is spent only where it adds value (writing the answer).

Intents (in priority order when several match):
  disease        symptoms / pests / sick animal          -> agentic RAG on disease KB (+ photo nudge)
  livestock_care vaccination / deworming schedule         -> herd reminders tool
  market         price / mandi / where to sell            -> mandi prices tool
  weather        rain / forecast / when to spray          -> weather tool
  schemes        yojana / subsidy / loan / insurance       -> schemes tool + scheme docs
  planning       which crop to grow / most profitable      -> crop planner tool
  general        any other farming question                -> agentic RAG (guides) -> web search
  greeting       hi / namaste
  off_topic      not about farming                         -> polite redirect
"""

from __future__ import annotations

import re

from src.farm_cycle import catalog

_LEX: dict[str, list[str]] = {
    "disease": [r"diseas", r"\bspots?\b", r"\bpatch(es)?\b", r"yellow(ing)?\s+leaves", r"leaves?\s+(are\s+)?(turning|curl|dry|yellow|brown)",
                r"\bwilt", r"\bblight", r"\brot\b", r"\brust\b", r"\bmildew", r"fung", r"\bpests?\b", r"\binsects?\b", r"\bworms?\b",
                r"\bcaterpillar", r"\baphid", r"\bkeed[ae]?\b", r"\bkida\b", r"\bkeet\b", r"\brog\b", r"bimari", r"beemari", r"\bsick\b",
                r"\bfever\b", r"\bbukhar", r"\bmastitis", r"\blump", r"swell", r"diarr", r"\bdast\b", r"not eating", r"chara nahi",
                r"\bsymptom", r"infect", r"\bdhabb", r"\bdaag\b", r"pile\s+patt", r"patt(e|i|iyan)\s+(peel|pile|sukh|murjh)",
                r"रोग", r"बीमार", r"कीड़", r"कीट", r"धब्ब", r"पीले\s*पत्त", r"बुखार", r"सूज", r"इलाज", r"\bilaj\b", r"\bcure\b", r"\btreat",
                # v2: broader symptom vocabulary (animals + plants)
                r"\budder", r"swoll", r"\bsores?\b", r"blister", r"\bdying\b", r"\bdied\b", r"\bdeath", r"not laying", r"\bweak\b",
                r"\bcough", r"runny nose", r"loose motion", r"\bpowder", r"turning yellow", r"\blesion", r"\bholes\b", r"\bdrying\b",
                r"\blimp", r"\bsujan\b", r"\bblotch", r"\bscab\b", r"\bcanker", r"\bmosaic", r"leaf\s*curl", r"\bgall", r"\bthan\s+me\b", r"\bchhal", r"\bukhta", r"\bmahu\b", r"jhulsa", r"दस्त", r"माहू", r"छाल"],
    "livestock_care": [r"vaccin", r"\bteeka\b", r"\btika(karan)?\b", r"deworm", r"\bkeedanashak\b", r"टीका", r"टीकाकरण", r"कृमि",
                       r"booster"],
    "market": [r"\bprices?\b", r"\brates?\b", r"\bbha+v\b", r"\bmandi", r"\bsell\b", r"\bselling\b", r"\bbech", r"\bmarket",
               r"मंडी", r"भाव", r"दाम", r"बेच", r"\bdaam\b", r"\bmsp\b",
               r"kitne\s+(me|mein|main)\s+(bik|jaa?y|ja\s?ra|uth)", r"\bbikega\b", r"\bbik(e|ta)\s+(ga|hai)", r"kitna\s+(milega|paisa)",
               r"कितने\s*में\s*(बिक|जा)", r"बिकेगा"],
    "weather": [r"weather", r"\brain", r"\bbaa?rish", r"\bmausam", r"forecast", r"temperature", r"\bfrost", r"\bpaala\b",
                r"\bheat\s*wave", r"when (should|to|can) (i )?spray", r"मौसम", r"बारिश", r"पाला", r"\bgarmi\b", r"\bthand",
                r"(day|time) to spray", r"how (hot|cold)", r"cold wave", r"गर्मी", r"ठंड", r"\baaj\b.*\bmausam"],
    "schemes": [r"scheme", r"yojana", r"subsid", r"\bloan", r"\bkcc\b", r"credit card", r"pm[\s-]?kisan", r"insurance", r"\bbima\b",
                r"pension", r"government (help|support)", r"sarkari", r"योजना", r"सब्सिडी", r"बीमा", r"लोन", r"सरकारी", r"pmfby", r"kusum"],
    "planning": [r"which crop", r"what (crop )?(should|to|can) i (grow|plant|sow)", r"what to (grow|plant|sow)", r"best crop",
                 r"most profitable", r"more profit", r"\bkaun?si fasal", r"kya (ugaa?u|ugaye|boun?|lagaun?)", r"\bkya bo(e|u)n?\b",
                 r"कौन सी फसल", r"क्या उगा", r"क्या बो", r"next (season|crop)", r"crop (plan|recommend)", r"\bfasal\s+(chun|plan)"],
    "general": [r"\bcrops?\b", r"\bfarm", r"\bsoil\b", r"fertili[sz]", r"\bkhad\b", r"\burea\b", r"\bmanure", r"compost", r"irrigat",
                r"\bwater\b", r"\bseeds?\b", r"\bsow", r"\bharvest", r"\byield", r"\bcow", r"\bbuffalo", r"\bgoat", r"\bsheep",
                r"poultry", r"\bchicken", r"\bhens?\b", r"dairy", r"\bmilk", r"\bdoodh", r"fodder", r"\bchara\b", r"income", r"profit",
                r"\bkamai", r"aamdani", r"organic", r"\bkheti", r"\bkisan", r"\bfasal", r"\bmitti", r"sinchai", r"agricult", r"tractor",
                r"storage", r"\bfpo\b", r"producer organi[sz]ation", r"\blagat\b", r"\bgaa?y\b", r"\bbhains", r"\bbakri", r"\bmurgi", r"खेती", r"फसल", r"मिट्टी", r"खाद", r"पानी", r"सिंचाई",
                r"गाय", r"भैंस", r"बकरी", r"दूध", r"किसान", r"कमाई", r"आमदनी", r"मुनाफ", r"\bmunafa"],
    "greeting": [r"^\s*(hi|hello|hey|namaste|namaskar|ram ram|sat sri akal|नमस्ते|नमस्कार|राम राम)[\s!.,]*$"],
}
# Devanagari has no \b-friendly word boundary (vowel signs are not \w): a Hindi pattern must not start
# inside another word ("भाव" price inside "संभावना" possibility was a v1 routing bug).
_DEVA_START = "(?<![\u0900-\u097F])"


def _guard(p: str) -> str:
    return _DEVA_START + p if re.match(r"[\u0900-\u097F]", p) else p


_RX = {k: re.compile("|".join(_guard(p) for p in v), re.IGNORECASE) for k, v in _LEX.items()}
# v2: planning outranks market/weather ("which crop gives more profit" is planning, not a price lookup).
PRIORITY = ["livestock_care", "disease", "planning", "market", "weather", "schemes", "general", "greeting"]

# Clearly non-farming topics that share words with farm intents ("bitcoin price", "stock market", "phone").
_NON_FARM = re.compile(r"bitcoin|crypto|stock market|share (price|market)|\bstocks?\b|\bnifty\b|\bsensex\b|\bmovie|cricket|"
                       r"\bphone\b|\bmobile\b|\blaptop|\bmusic\b|\bsong|\bjoke|\bessay|\bweight loss|lose weight|prime minister|capital of",
                       re.IGNORECASE)

# Hindi / Hinglish crop names -> catalog keys
CROP_ALIASES = {
    "wheat": ["wheat", "gehu", "gehun", "gehoon", "गेहूं", "गेहूँ"], "paddy": ["paddy", "rice", "dhan", "chawal", "धान", "चावल"],
    "maize": ["maize", "corn", "makka", "makki", "मक्का"], "cotton": ["cotton", "kapas", "narma", "कपास"],
    "mustard": ["mustard", "sarson", "sarso", "सरसों"], "gram": ["gram", "chickpea", "chana", "चना"],
    "tur": ["tur", "arhar", "toor", "pigeon pea", "अरहर", "तूर"], "moong": ["moong", "mung", "green gram", "मूंग"],
    "soybean": ["soybean", "soyabean", "soya", "सोयाबीन"], "groundnut": ["groundnut", "peanut", "mungfali", "moongphali", "मूंगफली"],
    "bajra": ["bajra", "pearl millet", "बाजरा"], "potato": ["potato", "aloo", "alu", "आलू"],
    "tomato": ["tomato", "tamatar", "टमाटर"], "onion": ["onion", "pyaz", "pyaaz", "kanda", "प्याज"],
    "sugarcane": ["sugarcane", "ganna", "गन्ना"],
}
_CROP_RX = {k: re.compile(r"(?<![a-z\u0900-\u097F])(" + "|".join(map(re.escape, v)) + r")(?![a-z])", re.IGNORECASE) for k, v in CROP_ALIASES.items()}


def detect_crop(text: str) -> str | None:
    for key, rx in _CROP_RX.items():
        if rx.search(text or ""):
            return key
    return None


# Hindi (Devanagari) names and common short forms for states farmers type or say.
STATE_ALIASES = {
    "उत्तर प्रदेश": "Uttar Pradesh", "यूपी": "Uttar Pradesh", " up ": "Uttar Pradesh", "मध्य प्रदेश": "Madhya Pradesh",
    " mp ": "Madhya Pradesh", "महाराष्ट्र": "Maharashtra", "पंजाब": "Punjab", "हरियाणा": "Haryana", "राजस्थान": "Rajasthan",
    "बिहार": "Bihar", "गुजरात": "Gujarat", "कर्नाटक": "Karnataka", "तमिलनाडु": "Tamil Nadu", "तमिल नाडु": "Tamil Nadu",
    "आंध्र प्रदेश": "Andhra Pradesh", "तेलंगाना": "Telangana", "पश्चिम बंगाल": "West Bengal", "ओडिशा": "Odisha",
    "उड़ीसा": "Odisha", "छत्तीसगढ़": "Chhattisgarh", "झारखंड": "Jharkhand", "असम": "Assam", "केरल": "Kerala",
    "उत्तराखंड": "Uttarakhand", "हिमाचल प्रदेश": "Himachal Pradesh", "हिमाचल": "Himachal Pradesh",
}


def detect_state(text: str) -> str | None:
    low = (text or "").lower()
    for st in catalog.INDIAN_STATES:
        if st.lower() in low:
            return st
    padded = f" {low} "
    for alias, st in STATE_ALIASES.items():
        if alias in padded and st in catalog.INDIAN_STATES:
            return st
    return None


def classify(text: str) -> dict:
    t = (text or "").strip()
    hits = [k for k in PRIORITY if _RX[k].search(t)]
    if _NON_FARM.search(t) and not detect_crop(t) and not _RX["disease"].search(t):
        hits = []
    # A crop name alone ("tomato?") is a farming question.
    if not hits and detect_crop(t):
        hits = ["general"]
    intent = hits[0] if hits else "off_topic"
    # "price of urea" / "loan for tractor": schemes/market beat general; "which crop is most profitable" is planning
    return {"intent": intent, "matched": hits, "crop": detect_crop(t), "state": detect_state(t)}
