"""
planner.py — "What should I grow?" A transparent, rule-based crop recommender.

No trained model on purpose: farmers and judges can see *why* a crop is ranked, every
factor is a number from a cited catalog, and it works offline. Score (0–100):

  season fit      30  crop is sown in the target season (hard filter if not)
  region fit      20  crop is commonly grown in the farmer's state
  water fit       20  crop water need vs the farmer's irrigation (rainfed / limited / assured)
  temperature fit 15  next-7-day mean temp inside the crop's comfort band (only for the current season)
  profit          15  net income per acre per MONTH (perishables at a bad-year price without storage),
                      min-max scaled across candidates — see PROFIT_BASIS
  risk penalty   −10  perishable crop and no storage / nearby market (price-crash risk)

Profit = yield × price − cost, all indicative catalog values, shown as ranges (±20%) so we never
promise an exact income. Data notes are returned with every response.
"""

from __future__ import annotations

from datetime import date

from src.farm_cycle import catalog

WATER_LEVEL = {"low": 0, "medium": 1, "high": 2}
IRRIGATION_LEVEL = {"rainfed": 0, "limited": 1, "assured": 2}
WEIGHTS = {"season": 30, "region": 20, "water": 20, "temperature": 15, "profit": 15, "risk": -10}
# v2 profit basis (env-switchable for the ablation in eval/farm_cycle_eval.py):
#   "per_acre"  v1: net per acre per crop (favoured 12-month sugarcane and price-volatile vegetables)
#   "per_month" net per acre per MONTH of field occupancy — crops of different duration become comparable
#   "per_month_risk" per_month, with perishables valued at a bad-year price when the farmer has no storage
PROFIT_BASIS = "per_month_risk"
BAD_YEAR_PRICE_FACTOR = 0.6  # perishable prices at harvest gluts commonly fall 40%+ (no MSP floor)


def _profit(c: dict, acres: float) -> dict:
    gross = c["yield_qtl_acre"] * c["price_qtl"]
    net = gross - c["cost_acre"]
    return {"gross_per_acre": round(gross), "cost_per_acre": c["cost_acre"], "net_per_acre": round(net),
            "net_total_low": round(net * acres * 0.8), "net_total_high": round(net * acres * 1.2),
            "price_basis": c["price_basis"], "price_qtl": c["price_qtl"], "yield_qtl_acre": c["yield_qtl_acre"]}


def recommend(state: str | None, season: str | None = None, irrigation: str = "limited", acres: float = 1.0,
              mean_temp_c: float | None = None, has_storage: bool = False, top_k: int = 5,
              today: date | None = None) -> dict:
    today = today or date.today()
    season = season or catalog.season_for_month(today.month)
    irr = IRRIGATION_LEVEL.get(irrigation, 1)
    acres = max(0.1, min(float(acres or 1.0), 500.0))
    rows = []
    for key, c in catalog.crops().items():
        if season not in c["seasons"]:
            continue
        reasons, score = [], WEIGHTS["season"]
        reasons.append(f"sown in {season}")
        if state and state in c["states"]:
            score += WEIGHTS["region"]
            reasons.append(f"commonly grown in {state}")
        elif state:
            reasons.append(f"less common in {state}")
        need = WATER_LEVEL[c["water"]]
        if need <= irr:
            score += WEIGHTS["water"]
            reasons.append(f"{c['water']} water need fits {irrigation} irrigation")
        elif need - irr == 1:
            score += WEIGHTS["water"] // 3
            reasons.append(f"needs more water ({c['water']}) than {irrigation} irrigation reliably gives")
        else:
            reasons.append("high water need — risky without assured irrigation")
        if mean_temp_c is not None:
            lo, hi = c["temp_c"]
            if lo <= mean_temp_c <= hi:
                score += WEIGHTS["temperature"]
                reasons.append(f"current temperature {mean_temp_c:.0f}°C suits it")
            else:
                reasons.append(f"current temperature {mean_temp_c:.0f}°C is outside its {lo}–{hi}°C comfort range")
        risk = []
        if c["perishable"] and not has_storage:
            score += WEIGHTS["risk"]
            risk.append("perishable: prices can crash at harvest — plan storage or contract buyers")
        if "volatile" in c["price_basis"]:
            risk.append("price is volatile year to year")
        if c["price_basis"].startswith(("MSP", "FRP")):
            reasons.append(f"government support price ({c['price_basis']}) limits downside")
        rows.append({"key": key, "name": c["name"], "name_hi": c.get("name_hi"), "score": score,
                     "duration_days": c["duration_days"], "water": c["water"], "reasons": reasons, "risks": risk,
                     "economics": _profit(c, acres)})
    if rows:  # profit component, min-max scaled across the candidates for this farmer
        cat = catalog.crops()
        for r in rows:
            c = cat[r["key"]]
            price = c["price_qtl"]
            if PROFIT_BASIS == "per_month_risk" and c["perishable"] and not has_storage:
                price *= BAD_YEAR_PRICE_FACTOR
            net = c["yield_qtl_acre"] * price - c["cost_acre"]
            r["economics"]["net_per_month"] = round((c["yield_qtl_acre"] * c["price_qtl"] - c["cost_acre"]) / (c["duration_days"] / 30))
            r["_rank_value"] = r["economics"]["net_per_acre"] if PROFIT_BASIS == "per_acre" else net / (c["duration_days"] / 30)
        nets = [r["_rank_value"] for r in rows]
        lo, hi = min(nets), max(nets)
        for r in rows:
            frac = 0.5 if hi == lo else (r.pop("_rank_value") - lo) / (hi - lo)
            r["score"] = round(r["score"] + WEIGHTS["profit"] * frac)
    rows.sort(key=lambda r: (-r["score"], -r["economics"]["net_per_acre"]))
    return {"season": season, "state": state, "irrigation": irrigation, "acres": acres,
            "mean_temp_c": mean_temp_c, "recommendations": rows[:top_k], "weights": WEIGHTS,
            "data_note": catalog.crops_meta()["_note"], "sources": catalog.crops_meta()["_sources"]}
