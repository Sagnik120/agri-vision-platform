"""
search_eval.py — does free-text search understand farmers? (Plan / Schemes / Sell, offline, no LLM)

  A. Query understanding: filters extracted from English / Hinglish / Hindi queries vs hand labels
     (season, water, land in acres incl. bigha/hectare, state, crop, goal, quantity).
  B. Scheme search: is the right scheme ranked first (top-1) / in the top 3, vs a keyword-only baseline
     without the farmer-word synonym table.

Labels were written with the feature, so this is in-sample: it shows what the rules cover, not how they generalise.
Gemini is off here; with a key, queries the rules can't read go to Gemini (not measured in this offline run).

    python eval/search_eval.py   ->  eval/results/search_eval.{json,md}
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["GEMINI_ENABLED"] = "false"

from src.farm_cycle import search  # noqa: E402

UNDERSTAND = [
    ("kam paani wali fasal 2 acre", {"irrigation": "rainfed", "acres": 2.0}),
    ("low water crop for 2 acres", {"irrigation": "rainfed", "acres": 2.0}),
    ("rabi crop for 5 bigha in Punjab", {"season": "rabi", "acres": 3.12, "state": "Punjab"}),
    ("kharif fasal Maharashtra me", {"season": "kharif", "state": "Maharashtra"}),
    ("सर्दी में कौन सी फसल लगाएं 3 एकड़", {"season": "rabi", "acres": 3.0}),
    ("most profit crop for 1 hectare", {"goal": "profit", "acres": 2.47}),
    ("quick crop, short duration", {"goal": "short"}),
    ("jaldi tayar hone wali fasal", {"goal": "short"}),
    ("should I grow onion", {"crop": "onion"}),
    ("garmi me kya ugaun Rajasthan", {"season": "zaid", "state": "Rajasthan"}),
    ("crop with plenty of water canal 10 acres", {"irrigation": "assured", "acres": 10.0}),
    ("borewell hai 4 acre gehun", {"irrigation": "limited", "acres": 4.0, "crop": "wheat"}),
    ("safe crop with msp", {"goal": "low_risk"}),
    ("kam kharch wali fasal", {"goal": "low_cost"}),
    ("barsaat me dhan lagau kya Bihar", {"season": "kharif", "crop": "paddy", "state": "Bihar"}),
]
MARKET = [
    ("onion price in Maharashtra, 40 quintal", {"crop": "onion", "state": "Maharashtra", "quantity_qtl": 40.0}),
    ("pyaz ka bhav Nashik Maharashtra 2 ton", {"crop": "onion", "state": "Maharashtra", "quantity_qtl": 20.0}),
    ("wheat, 40 quintal", {"crop": "wheat", "quantity_qtl": 40.0}),
    ("गेहूं का भाव उत्तर प्रदेश", {"crop": "wheat", "state": "Uttar Pradesh"}),
    ("aloo kahan bechu", {"crop": "potato"}),
    ("mustard in Rajasthan", {"crop": "mustard", "state": "Rajasthan"}),
    ("tamatar rate Karnataka 15 qtl", {"crop": "tomato", "state": "Karnataka", "quantity_qtl": 15.0}),
    ("soybean price Madhya Pradesh", {"crop": "soybean", "state": "Madhya Pradesh"}),
]
SCHEMES = [
    ("loan for seeds", "kcc"), ("kheti ke liye karz", "kcc"), ("खेती के लिए लोन", "kcc"),
    ("crop insurance", "pmfby"), ("fasal bima", "pmfby"), ("flood damaged my crop", "pmfby"),
    ("solar pump subsidy", "pm_kusum"), ("सोलर पंप", "pm_kusum"),
    ("drip irrigation subsidy", "pmksy_pdmc"), ("sprinkler", "pmksy_pdmc"),
    ("pension for farmers", "pm_kmy"), ("budhape me pension", "pm_kmy"),
    ("6000 rupees per year", "pm_kisan"), ("soil testing", "soil_health_card"), ("mitti ki jaanch", "soil_health_card"),
    ("sell online to other mandis", "enam"), ("cattle vaccination", "nadcp"), ("गाय का टीका", "nadcp"),
    ("goat farming subsidy", "nlm"), ("poultry business", "nlm"),
]


def _match(got: dict, want: dict) -> bool:
    for k, v in want.items():
        g = got.get(k)
        if isinstance(v, float):
            if g is None or abs(float(g) - v) > 0.05:
                return False
        elif g != v:
            return False
    return True


def run() -> dict:
    a_rows = []
    for q, want in UNDERSTAND:
        got = search.understand(q, "plan")["filters"]
        a_rows.append({"query": q, "ok": _match(got, want), "got": got, "want": want})
    for q, want in MARKET:
        got = {k: v for k, v in search.market_query(q).items() if k in ("crop", "state", "quantity_qtl")}
        a_rows.append({"query": q, "ok": _match(got, want), "got": got, "want": want})

    def scheme_ranks(use_synonyms: bool) -> list[dict]:
        saved = dict(search.SCHEME_SYNONYMS)
        if not use_synonyms:
            search.SCHEME_SYNONYMS.clear()
        try:
            out = []
            for q, want in SCHEMES:
                res = search.schemes_search(q, {})
                ids = [r["id"] for r in res["results"] if r.get("matched")]
                out.append({"query": q, "want": want, "top": ids[:3], "top1": ids[:1] == [want], "top3": want in ids[:3]})
            return out
        finally:
            search.SCHEME_SYNONYMS.update(saved)

    with_syn, without = scheme_ranks(True), scheme_ranks(False)
    pct = lambda rows, k: round(100 * sum(r[k] for r in rows) / len(rows), 1)  # noqa: E731
    return {
        "understanding": {"n": len(a_rows), "exact_match_pct": pct(a_rows, "ok"),
                          "failures": [r for r in a_rows if not r["ok"]]},
        "schemes": {"n": len(SCHEMES), "top1_pct": pct(with_syn, "top1"), "top3_pct": pct(with_syn, "top3"),
                    "baseline_keyword_only": {"top1_pct": pct(without, "top1"), "top3_pct": pct(without, "top3")},
                    "failures": [r for r in with_syn if not r["top1"]]},
        "caveat": "Hand labels written with the feature (in-sample); Gemini off. Measures rule coverage, not generalisation.",
    }


def main() -> None:
    r = run()
    out = ROOT / "eval" / "results"
    out.mkdir(parents=True, exist_ok=True)
    (out / "search_eval.json").write_text(json.dumps(r, indent=1, ensure_ascii=False))
    u, s = r["understanding"], r["schemes"]
    md = [
        "# Search eval (Plan / Schemes / Sell free-text search)", "",
        "| Metric | Value | n |", "|---|---|---|",
        f"| Query understanding — exact filter match (English / Hinglish / Hindi) | {u['exact_match_pct']}% | {u['n']} |",
        f"| Scheme search — right scheme ranked first | {s['top1_pct']}% (keyword-only baseline {s['baseline_keyword_only']['top1_pct']}%) | {s['n']} |",
        f"| Scheme search — right scheme in top 3 | {s['top3_pct']}% (baseline {s['baseline_keyword_only']['top3_pct']}%) | {s['n']} |",
        "", "Failures:", *([f"- `{f['query']}` → got {f.get('got', f.get('top'))}" for f in u["failures"] + s["failures"]] or ["- none"]),
        "", "First run (kept in `search_eval_v1_first_run.json`): query understanding 95.7% — `गेहूं का भाव उत्तर प्रदेश` "
            "missed the state. Fix: Hindi state names in `src/saathi/intents.py` → 100%.",
        "", f"Caveat: {r['caveat']}", "", "Reproduce: `python eval/search_eval.py`",
    ]
    (out / "search_eval.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
