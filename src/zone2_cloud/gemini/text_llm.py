"""
text_llm.py — free-tier-safe Gemini calls for the Kisan Saathi assistant.

Two calls:
  * generate_text(prompt)          plain generation (answers, query rewrites)
  * grounded_search(question)      Gemini + Google Search grounding = "web RAG": the
                                   model searches, reads and answers with source URLs

Every call passes through BUDGET, a persisted per-minute / per-day counter, so a
demo, a load test or an eval run can never exceed the free tier (and so never
bill). When the budget is spent, or Gemini is off, callers get None and fall
back to offline behaviour — the app keeps working.

Env (all optional):
  GEMINI_ENABLED=true, GEMINI_API_KEY=...      required to call at all
  GEMINI_CHAT_MODEL       default: GEMINI_MODEL or gemini-2.5-flash-lite
  GEMINI_BUDGET_RPM       default 8    (stay under the free-tier RPM)
  GEMINI_BUDGET_RPD       default 150  (stay under the free-tier RPD)
  GEMINI_SEARCH_RPD       default 40   (grounded searches per day, a subset of RPD)
  GEMINI_BUDGET_FILE      default var/gemini_budget.json
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from datetime import UTC, datetime
from pathlib import Path

log = logging.getLogger("agrivision.gemini")

_ROOT = Path(__file__).resolve().parents[3]


def gemini_ready() -> bool:
    key = os.environ.get("GEMINI_API_KEY", "")
    return (os.environ.get("GEMINI_ENABLED", "false").lower() == "true"
            and bool(key) and key != "your_gemini_api_key_here")


def chat_model() -> str:
    return os.environ.get("GEMINI_CHAT_MODEL") or os.environ.get("GEMINI_MODEL") or "gemini-2.5-flash-lite"


class BudgetGuard:
    """Persisted request budget. `take(kind)` returns False instead of exceeding a cap."""

    def __init__(self, path: Path | None = None, clock=time.time):
        self.path = path
        self.clock = clock
        self._lock = threading.Lock()

    def _file(self) -> Path:
        return self.path or Path(os.environ.get("GEMINI_BUDGET_FILE") or _ROOT / "var" / "gemini_budget.json")

    @staticmethod
    def _limits() -> dict:
        return {"rpm": int(os.environ.get("GEMINI_BUDGET_RPM", "8")),
                "rpd": int(os.environ.get("GEMINI_BUDGET_RPD", "150")),
                "search_rpd": int(os.environ.get("GEMINI_SEARCH_RPD", "40"))}

    def _load(self, today: str) -> dict:
        try:
            state = json.loads(self._file().read_text())
        except (OSError, ValueError):
            state = {}
        if state.get("day") != today:  # free-tier quotas reset daily
            state = {"day": today, "count": 0, "search": 0, "recent": []}
        return state

    def take(self, kind: str = "text") -> bool:
        now = self.clock()
        today = datetime.fromtimestamp(now, UTC).strftime("%Y-%m-%d")
        lim = self._limits()
        with self._lock:
            st = self._load(today)
            st["recent"] = [t for t in st["recent"] if now - t < 60]
            if len(st["recent"]) >= lim["rpm"] or st["count"] >= lim["rpd"]:
                return False
            if kind == "search" and st["search"] >= lim["search_rpd"]:
                return False
            st["recent"].append(now)
            st["count"] += 1
            if kind == "search":
                st["search"] += 1
            f = self._file()
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(st))
            return True

    def status(self) -> dict:
        now = self.clock()
        st = self._load(datetime.fromtimestamp(now, UTC).strftime("%Y-%m-%d"))
        lim = self._limits()
        return {"used_today": st["count"], "search_today": st["search"], **lim,
                "last_minute": len([t for t in st["recent"] if now - t < 60])}


BUDGET = BudgetGuard()


def _client():
    from google import genai
    from google.genai import types

    timeout_ms = int(float(os.environ.get("GEMINI_TIMEOUT_S", "25")) * 1000)
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(timeout=timeout_ms))


def _call(fn):
    """One attempt through the shared cloud circuit breaker; never raises to callers."""
    from src.zone2_cloud.resilience import CLOUD_BREAKER, CircuitOpenError
    try:
        return CLOUD_BREAKER.call(fn)
    except CircuitOpenError:
        return None
    except Exception as e:  # noqa: BLE001 - offline fallback is the contract
        log.warning("Gemini call failed: %s", type(e).__name__)
        return None


def generate_text(prompt: str, temperature: float = 0.3, max_tokens: int = 700) -> str | None:
    if not gemini_ready() or not BUDGET.take("text"):
        return None

    def run():
        from google.genai import types
        resp = _client().models.generate_content(
            model=chat_model(), contents=prompt,
            config=types.GenerateContentConfig(temperature=temperature, max_output_tokens=max_tokens))
        return (resp.text or "").strip()

    return _call(run) or None


def grounded_search(question: str, instructions: str = "") -> dict | None:
    """Gemini answers with Google Search grounding. Returns {text, sources:[{title,url}]} or None."""
    if not gemini_ready() or not BUDGET.take("search"):
        return None

    def run():
        from google.genai import types
        resp = _client().models.generate_content(
            model=chat_model(), contents=f"{instructions}\n\nQuestion: {question}".strip(),
            config=types.GenerateContentConfig(
                tools=[types.Tool(google_search=types.GoogleSearch())], temperature=0.2, max_output_tokens=800))
        sources = []
        try:
            meta = resp.candidates[0].grounding_metadata
            for ch in (meta.grounding_chunks or []):
                if ch.web and ch.web.uri:
                    sources.append({"title": ch.web.title or ch.web.uri, "url": ch.web.uri})
        except (AttributeError, IndexError, TypeError):
            pass
        return {"text": (resp.text or "").strip(), "sources": sources[:5]}

    out = _call(run)
    return out if out and out.get("text") else None
