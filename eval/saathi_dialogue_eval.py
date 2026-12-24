"""Kisan Saathi multi-turn behaviour: does it act like a helper (asks, remembers, adapts) rather than a menu?

    python eval/saathi_dialogue_eval.py        # offline: temp DB, stubbed weather/mandi data, no LLM

Runs every scripted conversation twice — dialogue layer ON (v3) and OFF (SAATHI_DIALOGUE=off, the v2 single-turn
assistant) — so the before -> after delta changes exactly one variable. Writes eval/results/saathi_dialogue_eval.{json,md}.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["GEMINI_ENABLED"] = "false"
os.environ["TRANSLATION_ENABLED"] = "false"
os.environ.pop("LOCAL_LLM_URL", None)
os.environ.pop("DATABASE_URL", None)

from src.farm_cycle import market, weather  # noqa: E402
from src.saathi import assistant  # noqa: E402
from src.zone3_memory.db import engine, farm_memory  # noqa: E402


def _stub_network() -> None:
    weather.forecast = lambda place=None, **k: {
        "available": True, "location": {"name": place or "Agra"},
        "days": [{"date": "2026-12-24", "tmax": 21, "tmin": 7, "rain_mm": 0, "rain_prob": 0, "wind_kmh": 5, "et0_mm": 2, "rh": 60}] * 7,
        "advisories": [{"kind": "spray_window", "message": "Good days to spray.", "message_hi": "छिड़काव के अच्छे दिन।"}]}
    weather.geocode = lambda p: None
    market.best_markets = lambda crop, state, loc, quantity_qtl=10, **k: {
        "markets": [{"market": "X"}], "best": None, "insight": None, "msp": None, "msp_basis": None, "msp_tip": None,
        "summary": {"min": 1000, "max": 1200, "median": 1100, "count": 3}, "data": {"source": "live"}}


def _check(turn: dict, r: dict) -> list[str]:
    fails, ans = [], r["answer"].lower()
    if "intent" in turn and r["intent"] not in turn["intent"]:
        fails.append(f"intent {r['intent']} not in {turn['intent']}")
    if "contains" in turn and not any(c.lower() in ans for c in turn["contains"]):
        fails.append(f"answer lacks any of {turn['contains']}")
    if any(c.lower() in ans for c in turn.get("not_contains", [])):
        fails.append(f"answer has forbidden {turn['not_contains']}")
    if "action" in turn and (r.get("action") or {}).get("type") != turn["action"]:
        fails.append(f"action {r.get('action')} != {turn['action']}")
    if "expect_photo" in turn and r.get("expect_photo") != turn["expect_photo"]:
        fails.append(f"expect_photo {r.get('expect_photo')} != {turn['expect_photo']}")
    return fails


def run(dialogues: list[dict], mode: str) -> dict:
    os.environ["SAATHI_DIALOGUE"] = mode
    tmp = tempfile.mkdtemp(prefix="saathi_dlg_")
    farm_memory.init_db(str(Path(tmp) / "farm.db"))
    with engine.connect() as conn:
        conn.execute("INSERT INTO farm (farm_id, phone, farmer_name, location) VALUES (?,?,?,?)",
                     ("EVAL", "9000000099", "Eval Farmer", "Uttar Pradesh"))
    turns = passed = 0
    failures, conv_ok = [], 0
    for d in dialogues:
        sid, ok = None, True
        for t in d["turns"]:
            r = assistant.respond("EVAL", t["user"], session_id=sid, lang=t.get("lang", "en"), allow_web=False)
            sid = r["session_id"]
            f = _check(t, r)
            turns += 1
            passed += not f
            if f:
                ok = False
                failures.append({"dialogue": d["name"], "user": t["user"], "why": f, "got": r["answer"][:140]})
        conv_ok += ok
    return {"turn_pass_rate": round(passed / turns, 4), "dialogue_pass_rate": round(conv_ok / len(dialogues), 4),
            "n_turns": turns, "failures": failures}


def main() -> None:
    _stub_network()
    dialogues = json.loads((ROOT / "eval" / "saathi_dialogues.json").read_text())["dialogues"]
    on, off = run(dialogues, "on"), run(dialogues, "off")
    res = {"n_dialogues": len(dialogues), "n_turns": on["n_turns"], "pass_rate": on["turn_pass_rate"],
           "baseline_pass_rate": off["turn_pass_rate"], "dialogues_fully_passed": on["dialogue_pass_rate"],
           "baseline_dialogues_fully_passed": off["dialogue_pass_rate"], "failures": on["failures"],
           "baseline_failures": off["failures"]}
    out = ROOT / "eval" / "results"
    (out / "saathi_dialogue_eval.json").write_text(json.dumps(res, ensure_ascii=False, indent=2))
    md = ["# Kisan Saathi dialogue eval", "",
          f"{res['n_dialogues']} scripted conversations, {res['n_turns']} turns (EN/HI/Hinglish). Offline. "
          "`python eval/saathi_dialogue_eval.py`", "",
          "| variant | turns passed | whole conversations passed |", "|---|---|---|",
          f"| v2 single-turn (dialogue layer off) | {off['turn_pass_rate']:.1%} | {off['dialogue_pass_rate']:.1%} |",
          f"| **v3 dialogue layer on** | **{on['turn_pass_rate']:.1%}** | **{on['dialogue_pass_rate']:.1%}** |", ""]
    if on["failures"]:
        md += ["Remaining failures (v3):", *[f"- *{f['dialogue']}* — `{f['user']}`: {'; '.join(f['why'])}" for f in on["failures"]], ""]
    md += ["What the baseline gets wrong: " + "; ".join(sorted({f["dialogue"] for f in off["failures"]})), "",
           "Caveat: scripted and in-sample after fixes; the live Gemini path (free-form understanding) is measured separately."]
    (out / "saathi_dialogue_eval.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
