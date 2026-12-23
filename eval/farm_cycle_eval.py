"""
farm_cycle_eval.py — do the Plan / Schemes / Sell features give sensible, valuable answers?

  1. Planner plausibility: for state × season cases, is a crop that state is a top producer of (DES / Agri
     statistics "major producing states") in the planner's top 3? Rule-based planner, no training.
  2. Scheme rules: precision / recall of "eligible" vs hand-labelled farmer personas (from scheme guidelines).
  3. Sell value: on REAL mandi records (data/mandi_snapshot.json, data.gov.in Agmarknet), for a farmer in each
     district that appears in the data, how often is the best mandi *after transport* different from (a) the
     highest-price mandi and (b) the nearest mandi, and how many ₹/quintal does choosing by net price add?
     Uses free Open-Meteo geocoding (cached); --offline skips part 3.

Run: .venv/bin/python eval/farm_cycle_eval.py [--offline]
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.farm_cycle import market, planner, schemes

OUT = ROOT / "eval" / "results"

# (state, season, irrigation, acceptable crops) — staple(s) the state is a leading producer of in that season.
PLANNER_CASES = [
    ("Punjab", "rabi", "assured", {"wheat", "potato"}),
    ("Haryana", "rabi", "assured", {"wheat", "mustard"}),
    ("Rajasthan", "rabi", "limited", {"mustard", "gram", "wheat"}),
    ("Madhya Pradesh", "rabi", "limited", {"gram", "wheat"}),
    ("Uttar Pradesh", "rabi", "assured", {"wheat", "potato"}),
    ("West Bengal", "rabi", "assured", {"potato", "mustard"}),
    ("Madhya Pradesh", "kharif", "rainfed", {"soybean"}),
    ("Maharashtra", "kharif", "rainfed", {"soybean", "cotton", "tur"}),
    ("Gujarat", "kharif", "limited", {"groundnut", "cotton"}),
    ("Rajasthan", "kharif", "rainfed", {"bajra", "moong", "groundnut"}),
    ("Punjab", "kharif", "assured", {"paddy", "cotton", "maize"}),
    ("West Bengal", "kharif", "assured", {"paddy"}),
    ("Karnataka", "kharif", "limited", {"maize", "tur", "groundnut"}),
    ("Telangana", "kharif", "limited", {"cotton", "paddy", "maize"}),
    ("Uttar Pradesh", "zaid", "assured", {"moong", "sugarcane"}),
]

# persona -> scheme ids that must be in "eligible" (and those that must NOT be)
PERSONAS = [
    ({"owns_land": True, "land_acres": 2, "age": 30, "grows_crops": True, "income_tax_payer": False, "govt_employee": False,
      "has_livestock": False, "irrigation": "limited"},
     {"pm_kisan", "pm_kmy", "pmfby", "kcc", "soil_health_card", "pmksy_pdmc", "pm_kusum", "enam"}, {"nadcp", "nlm"}),
    ({"owns_land": True, "land_acres": 12, "age": 50, "grows_crops": True, "income_tax_payer": True, "govt_employee": False,
      "has_livestock": True, "irrigation": "assured"},
     {"pmfby", "kcc", "soil_health_card", "pmksy_pdmc", "nadcp"}, {"pm_kisan", "pm_kmy"}),
    ({"owns_land": False, "grows_crops": True, "age": 28, "has_livestock": False, "income_tax_payer": False, "govt_employee": False},
     {"pmfby", "kcc", "enam"}, {"pm_kisan", "pm_kmy", "pm_kusum"}),
    ({"owns_land": False, "grows_crops": False, "has_livestock": True, "age": 35},
     {"kcc", "nadcp", "nlm"}, {"pm_kisan", "pmfby"}),
    ({"owns_land": True, "land_acres": 3, "age": 45, "grows_crops": True, "income_tax_payer": False, "govt_employee": True,
      "irrigation": "rainfed", "has_livestock": False},
     {"pmfby", "kcc"}, {"pm_kisan", "pm_kmy", "pmksy_pdmc"}),
    ({"owns_land": True, "land_acres": 1, "age": 22, "grows_crops": True, "income_tax_payer": False, "govt_employee": False,
      "has_livestock": True, "irrigation": "rainfed"},
     {"pm_kisan", "pm_kmy", "pmfby", "kcc", "nadcp"}, {"pmksy_pdmc"}),
]


def eval_planner(basis: str | None = None) -> dict:
    saved = planner.PROFIT_BASIS
    if basis:
        planner.PROFIT_BASIS = basis
    rows = []
    for state, season, irr, ok in PLANNER_CASES:
        r = planner.recommend(state, season, irr, 2.0, top_k=3)
        top = [c["key"] for c in r["recommendations"]]
        rows.append({"state": state, "season": season, "irrigation": irr, "top3": top, "expected_any": sorted(ok),
                     "hit": bool(set(top) & ok), "top1_hit": bool(top and top[0] in ok)})
    planner.PROFIT_BASIS = saved
    return {"profit_basis": basis or saved, "n": len(rows), "top3_hit_rate": round(sum(r["hit"] for r in rows) / len(rows), 3),
            "top1_hit_rate": round(sum(r["top1_hit"] for r in rows) / len(rows), 3), "cases": rows}


def eval_schemes() -> dict:
    tp = fp = fn = 0
    rows = []
    for persona, must, must_not in PERSONAS:
        got = {s["id"] for s in schemes.match(persona)["eligible"]}
        tp += len(got & must)
        fn += len(must - got)
        fp += len(got & must_not)
        rows.append({"persona": persona, "eligible": sorted(got), "missed": sorted(must - got), "wrongly_eligible": sorted(got & must_not)})
    return {"n_personas": len(PERSONAS), "recall": round(tp / (tp + fn), 3), "precision_on_excluded": round(1 - fp / max(1, tp + fp), 3),
            "false_eligible": fp, "missed": fn, "rows": rows}


def eval_market() -> dict:
    snap = json.loads(market.SNAPSHOT.read_text())
    groups: dict[tuple, list] = defaultdict(list)
    for r in snap["records"]:
        groups[(r["commodity"], r["state"])].append(r)
    key_for = {v: k for k, v in market.COMMODITY.items()}
    cases = []
    for (commodity, state), recs in groups.items():
        crop = key_for.get(commodity)
        districts = sorted({r["district"] for r in recs})
        if not crop or len({r["market"] for r in recs}) < 3:
            continue
        for d in districts[:4]:  # farmer located in an in-data district
            res = market.best_markets(crop, state, f"{d}, {state}", quantity_qtl=10)
            ms = [m for m in res["markets"] if m["distance_km"] is not None]
            if len(ms) < 3 or not res["origin"]:
                continue
            best = max(ms, key=lambda m: m["net_per_qtl"])
            highest = max(ms, key=lambda m: m["modal_price"])
            nearest = min(ms, key=lambda m: m["distance_km"])
            cases.append({"crop": crop, "state": state, "farmer_district": d, "n_markets": len(ms),
                          "best": best["market"], "highest_price": highest["market"], "nearest": nearest["market"],
                          "best_differs_from_highest": best["market"] != highest["market"],
                          "best_differs_from_nearest": best["market"] != nearest["market"],
                          "gain_vs_nearest_rs_qtl": best["net_per_qtl"] - nearest["net_per_qtl"],
                          "gain_vs_highest_rs_qtl": best["net_per_qtl"] - highest["net_per_qtl"]})
    if not cases:
        return {"skipped": "no geocodable cases (offline?)"}
    g_near = [c["gain_vs_nearest_rs_qtl"] for c in cases]
    g_high = [c["gain_vs_highest_rs_qtl"] for c in cases]
    return {
        "snapshot_date": snap["fetched"], "n_cases": len(cases),
        "best_differs_from_highest_price": round(sum(c["best_differs_from_highest"] for c in cases) / len(cases), 3),
        "best_differs_from_nearest": round(sum(c["best_differs_from_nearest"] for c in cases) / len(cases), 3),
        "gain_vs_nearest_rs_per_qtl": {"median": statistics.median(g_near), "mean": round(statistics.mean(g_near), 1), "max": max(g_near)},
        "gain_vs_highest_price_rs_per_qtl": {"median": statistics.median(g_high), "mean": round(statistics.mean(g_high), 1), "max": max(g_high)},
        "assumptions": {"transport_rs_per_qtl_km": market.DEFAULT_TRANSPORT_RS_PER_QTL_KM, "market_charges_pct": market.DEFAULT_MARKET_CHARGES_PCT,
                        "road_factor": market.ROAD_FACTOR},
        "cases": cases,
    }


def to_md(r: dict) -> str:
    p, s, m = r["planner"], r["schemes"], r.get("market", {})
    lines = ["# Farm-cycle features eval", "", "Generated by `eval/farm_cycle_eval.py`.", "",
             "## 1. Crop planner plausibility", "",
             f"{p['n']} state × season cases; a hit = a crop the state is a leading producer of (that season) is in the planner's top 3.", "",
             f"- **Top-3 hit rate {p['top3_hit_rate']:.0%}**, top-1 hit rate {p['top1_hit_rate']:.0%}", "",
             "| state | season | water | planner top 3 | expected any of | hit |", "|---|---|---|---|---|---|"]
    lines += [f"| {c['state']} | {c['season']} | {c['irrigation']} | {', '.join(c['top3'])} | {', '.join(c['expected_any'])} | {'✓' if c['hit'] else '✗'} |" for c in p["cases"]]
    lines += ["", "Ablation — one variable (profit basis) changed at a time:", "", "| profit basis | top-3 hit | top-1 hit |", "|---|---|---|"]
    lines += [f"| {b} | {v['top3_hit_rate']:.0%} | {v['top1_hit_rate']:.0%} |" for b, v in r["planner_ablation"].items()]
    lines += ["", "## 2. Scheme eligibility rules", "",
              (f"- {s['n_personas']} labelled personas: **recall {s['recall']:.0%}** of schemes they qualify for; "
              f"{s['false_eligible']} scheme(s) wrongly shown as eligible; {s['missed']} missed."), "",
              "## 3. Sell: value of ranking mandis by money-in-hand", ""]
    if m.get("skipped"):
        lines.append(f"Skipped: {m['skipped']}")
    else:
        lines += [(f"Real Agmarknet records from {m['snapshot_date']}; {m['n_cases']} (crop, state, farmer-district) cases with ≥3 geocoded mandis. "
                  f"Transport ₹{m['assumptions']['transport_rs_per_qtl_km']}/qtl/km × road factor {m['assumptions']['road_factor']}, "
                  f"market charges {m['assumptions']['market_charges_pct']}%."), "",
                  (f"- The best mandi after transport is **not the highest-price mandi in {m['best_differs_from_highest_price']:.0%}** of cases, "
                  f"and not the nearest mandi in {m['best_differs_from_nearest']:.0%}."),
                  (f"- Gain vs selling at the nearest mandi: median ₹{m['gain_vs_nearest_rs_per_qtl']['median']}/qtl, mean ₹{m['gain_vs_nearest_rs_per_qtl']['mean']}/qtl "
                  f"(max ₹{m['gain_vs_nearest_rs_per_qtl']['max']})."),
                  (f"- Gain vs driving to the highest-price mandi: median ₹{m['gain_vs_highest_price_rs_per_qtl']['median']}/qtl "
                  f"(max ₹{m['gain_vs_highest_price_rs_per_qtl']['max']})."),
                  "", "Caveat: straight-line distance × 1.3, a flat transport rate, and one day's prices — a decision aid, not a guarantee."]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    res = {"planner": eval_planner(), "schemes": eval_schemes(),
           "planner_ablation": {b: {k: v for k, v in eval_planner(b).items() if k != "cases"} for b in ("per_acre", "per_month", "per_month_risk")}}
    res["market"] = {"skipped": "--offline"} if args.offline else eval_market()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "farm_cycle_eval.json").write_text(json.dumps(res, indent=1, ensure_ascii=False))
    (OUT / "farm_cycle_eval.md").write_text(to_md(res))
    print(to_md(res))


if __name__ == "__main__":
    main()
