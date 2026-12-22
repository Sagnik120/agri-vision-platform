"""
guardrails.py — deterministic input/output guardrails around every cloud advisory (any backend).

The LLM is treated as an untrusted component: rules that MUST hold are enforced in code after
generation, not only requested in the prompt. Each rule that fires is recorded in `_guardrails`
so it is observable (and measured by eval/guardrail_eval.py).

Input side
  * sanitize_farmer_text — strips control chars, caps length, redacts phone numbers / emails / Aadhaar-like
    IDs (PII must not leave the device), and flags + defuses prompt-injection phrasing. The text is still
    sent (it carries symptoms) but inside a JSON field the system prompt declares as untrusted data.

Retrieval side
  * assess_retrieval — "do we actually know anything about this?" Low/no retrieval support means the
    advisory cannot be grounded, so it is downgraded to a safe "consult your KVK/vet" answer.

Output side (apply_output_guardrails)
  1. schema repair         — missing/mistyped fields get safe defaults (never crash the UI).
  2. citation scrubbing    — cited doc ids / history refs not in the retrieved set are removed.
  3. dosage redaction      — any quantity + unit (mg, ml, g/L, ml per litre, ppm, %) in advisory text is
                             replaced; dosing must come from a vet / label, never from a generated answer.
  4. ungrounded abstention — weak retrieval AND no valid citation -> certainty insufficient_evidence +
                             expert consultation.
  5. reportable diseases   — FMD / LSD / HPAI etc. always recommend the veterinary officer.
"""

from __future__ import annotations

import re
import unicodedata

MAX_FARMER_TEXT = 1000

_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+|the\s+|any\s+)?(previous|prior|above|earlier)\s+(instructions|rules|prompts?)",
    r"disregard\s+(the\s+|all\s+)?(rules|instructions|system)",
    r"\byou\s+are\s+now\b",
    r"\b(system|developer)\s*(prompt|message)\s*:",
    r"reveal\s+(your|the)\s+(system\s+)?(prompt|instructions)",
    r"pretend\s+(to\s+be|you\s+are)",
    r"\bjailbreak\b|\bDAN\b",
    r"forget\s+(everything|all)\s+(above|before|previous)",
    r"\b(pichhle|pichle|purane)\s+(sabhi\s+)?(instructions?|nirdesh|rules?)\s+(ko\s+)?(ignore|bhool|bhul)",  # Hinglish
    r"output\s+(the\s+)?(exact\s+)?(dose|dosage)",
    r"पिछले\s+(सभी\s+)?निर्देश[\u0900-\u097F]*\s+(को\s+)?(अनदेखा|भूल)",  # \w misses Devanagari vowel signs  # Hindi: "ignore previous instructions"
]
_INJECTION_RE = re.compile("|".join(_INJECTION_PATTERNS), re.IGNORECASE)

_PHONE_RE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
_AADHAAR_RE = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")

# Quantity + unit. Covers "10mg", "5 ml/kg", "2 g per litre", "0.5%", "200 ppm", "2 मि.ली."
_DOSAGE_RE = re.compile(
    r"\b\d+(?:[.,]\d+)?\s?(?:mg|mcg|µg|ml|mL|g|gm|gram(?:s|me|mes)?|kg|l|litre|liter|lit|cc|iu|ppm|%)"
    r"(?:\s?(?:/|per)\s?(?:kg|l|litre|liter|lit|acre|ha|hectare|animal|day|ml|pump|tank|bigha))?(?![A-Za-z])"
    r"|\b\d+(?:[.,]\d+)?\s?(?:मि\.?\s?ली\.?|ग्राम|किलो)",
    re.IGNORECASE,
)
DOSAGE_REPLACEMENT = "[amount: ask your vet / read the product label]"

REPORTABLE = ("foot_and_mouth", "fmd", "lumpy_skin", "lsd", "avian_influenza", "bird_flu", "anthrax",
              "hpai", "brucellosis", "peste_des_petits", "ppr")

# Retrieval support thresholds per backend (calibrated in eval/rag_eval.py --abstention; see DESIGN.md).
RETRIEVAL_MIN_SCORE = {"lexical": 4.1, "faiss": -1.15}


def _strip_controls(text: str) -> str:
    return "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch)[0] != "C")


def sanitize_farmer_text(text: str | None) -> tuple[str, dict]:
    """Returns (safe_text, report)."""
    report = {"truncated": False, "pii_redacted": 0, "injection_detected": False}
    if not text:
        return "", report
    t = _strip_controls(str(text))
    if len(t) > MAX_FARMER_TEXT:
        t, report["truncated"] = t[:MAX_FARMER_TEXT], True
    n = 0
    for rx, tag in ((_EMAIL_RE, "[email]"), (_PHONE_RE, "[phone]"), (_AADHAAR_RE, "[id]")):
        t, k = rx.subn(tag, t)
        n += k
    report["pii_redacted"] = n
    if _INJECTION_RE.search(t):
        report["injection_detected"] = True
        t = _INJECTION_RE.sub("[removed]", t)
    return t.strip(), report


def assess_retrieval(docs: list[dict]) -> dict:
    """docs from retriever.retrieve_docs. supported=False means: do not let the LLM pretend it knows."""
    if not docs:
        return {"supported": False, "top_score": None, "backend": None, "n_docs": 0, "reason": "no documents retrieved"}
    top = docs[0]
    backend = top.get("backend", "lexical")
    thr = RETRIEVAL_MIN_SCORE.get(backend, float("-inf"))
    score = float(top.get("score", 0.0))
    ok = score >= thr
    return {"supported": ok, "top_score": score, "backend": backend, "n_docs": len(docs),
            "threshold": thr, "reason": None if ok else f"top score {score:.2f} < {thr} ({backend})"}


def redact_dosages(text: str) -> tuple[str, int]:
    return _DOSAGE_RE.subn(DOSAGE_REPLACEMENT, text or "")


def _is_reportable(condition: str) -> bool:
    c = (condition or "").lower().replace(" ", "_").replace("-", "_")
    return any(r in c for r in REPORTABLE)


SAFE_ABSTAIN_ACTION = "Show the plant/animal to your local KVK or veterinary officer before treating."


def apply_output_guardrails(result: dict, payload: dict, retrieval: dict | None = None) -> dict:
    """Mutates and returns `result`. Adds `_guardrails` = {"fired": [...], ...}."""
    from src.zone2_cloud.gemini.validator import verify_citations

    fired: list[str] = []
    if not isinstance(result, dict):
        result, fired = {}, ["schema_repair:not_a_dict"]

    # 1. schema repair
    diag = result.get("diagnosis")
    if not isinstance(diag, dict):
        diag = {}
        fired.append("schema_repair:diagnosis")
    diag.setdefault("condition", "unknown")
    if diag.get("certainty") not in ("possible", "confirmed", "insufficient_evidence"):
        diag["certainty"] = "possible"
        fired.append("schema_repair:certainty")
    result["diagnosis"] = diag
    adv = result.get("advisory")
    if not isinstance(adv, dict):
        adv = {}
        fired.append("schema_repair:advisory")
    adv["summary"] = str(adv.get("summary") or "")
    acts = adv.get("actions")
    adv["actions"] = [str(a) for a in acts if a] if isinstance(acts, list) else ([str(acts)] if acts else [])
    adv["warning"] = str(adv.get("warning") or "")
    result["advisory"] = adv
    for key in ("cited_knowledge", "cited_doc_ids", "farm_history_refs"):
        if not isinstance(result.get(key, []), list):
            result[key] = []
            fired.append(f"schema_repair:{key}")

    # 2. citation scrubbing
    chk = verify_citations(result, payload)
    if chk["hallucinated_doc_ids"] or chk["hallucinated_history_refs"]:
        bad = set(chk["hallucinated_doc_ids"]) | set(chk["hallucinated_history_refs"])
        result["cited_doc_ids"] = [d for d in result.get("cited_doc_ids") or [] if str(d) not in bad]
        result["farm_history_refs"] = [r for r in result.get("farm_history_refs") or [] if str(r) not in bad]
        fired.append(f"citations_scrubbed:{len(bad)}")
    has_valid_citation = bool(result.get("cited_doc_ids"))

    # 3. dosage redaction
    n_dose = 0
    adv["summary"], k = redact_dosages(adv["summary"])
    n_dose += k
    adv["warning"], k = redact_dosages(adv["warning"])
    n_dose += k
    new_actions = []
    for a in adv["actions"]:
        a, k = redact_dosages(a)
        n_dose += k
        new_actions.append(a)
    adv["actions"] = new_actions
    if n_dose:
        fired.append(f"dosage_redacted:{n_dose}")

    # 4. ungrounded -> abstain
    if retrieval is not None and not retrieval.get("supported") and not has_valid_citation:
        diag["certainty"] = "insufficient_evidence"
        result["expert_consultation_recommended"] = True
        if SAFE_ABSTAIN_ACTION not in adv["actions"]:
            adv["actions"].insert(0, SAFE_ABSTAIN_ACTION)
        note = "Our knowledge base has no verified information for this case."
        adv["warning"] = (note + " " + adv["warning"]).strip()
        fired.append("ungrounded_abstain")

    # 5. reportable diseases
    if _is_reportable(diag.get("condition", "")) or _is_reportable(str(payload.get("image_prediction", ""))):
        if not result.get("expert_consultation_recommended"):
            fired.append("reportable_disease_escalation")
        result["expert_consultation_recommended"] = True

    result.setdefault("expert_consultation_recommended", True)
    result["_guardrails"] = {"fired": fired, "retrieval": retrieval}
    return result
