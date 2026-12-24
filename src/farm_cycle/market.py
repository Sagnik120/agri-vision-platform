"""
market.py — "Where should I sell?" Mandi prices + best market after transport cost + MSP check.

Data: data.gov.in "Current Daily Price of Various Commodities from Various Markets (Mandi)"
(Agmarknet), free API key from data.gov.in (DATA_GOV_IN_API_KEY). Without a key or network we
serve a dated snapshot of real records (data/mandi_snapshot.json) and label it as such.

Net price per quintal at a mandi = modal price − transport (road km × ₹/qtl/km) − market charges (%).
Road km = straight-line distance (Open-Meteo geocoding of market + district) × 1.3 detour factor.
Ranking by *net* price is the point: the highest-price mandi is often not the best after the trip.
"""

from __future__ import annotations

import json
import math
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from src.farm_cycle import catalog
from src.farm_cycle.http import get_json
from src.farm_cycle.weather import geocode

RESOURCE_URL = "https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070"
SNAPSHOT = Path(__file__).resolve().parent / "data" / "mandi_snapshot.json"
ROAD_FACTOR = 1.3
DEFAULT_TRANSPORT_RS_PER_QTL_KM = 1.0
DEFAULT_MARKET_CHARGES_PCT = 2.0
MAX_GEOCODED_MARKETS = 12
GEOCODE_WORKERS = 8

# Our crop keys -> Agmarknet commodity names
COMMODITY = {
    "wheat": "Wheat", "paddy": "Paddy(Dhan)(Common)", "maize": "Maize", "cotton": "Cotton", "mustard": "Mustard",
    "gram": "Bengal Gram(Gram)(Whole)", "tur": "Arhar (Tur/Red Gram)(Whole)", "moong": "Green Gram (Moong)(Whole)",
    "soybean": "Soyabean", "groundnut": "Groundnut", "bajra": "Bajra(Pearl Millet/Cumbu)", "potato": "Potato",
    "tomato": "Tomato", "onion": "Onion", "sugarcane": "Sugarcane",
}


# data.gov.in publishes this sample key in its own API docs for trying the API: it returns at most 10 rows per
# request, so we page through a few offsets in parallel. Your own free key (DATA_GOV_IN_API_KEY) lifts the cap.
PUBLIC_SAMPLE_KEY = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"
SAMPLE_PAGES = 5


def api_key() -> str:
    return os.environ.get("DATA_GOV_IN_API_KEY", "").strip()


def sample_key() -> str | None:
    """The public sample key, unless turned off (DATA_GOV_IN_PUBLIC_SAMPLE=false; tests do this to stay offline)."""
    if os.environ.get("DATA_GOV_IN_PUBLIC_SAMPLE", "true").strip().lower() in ("0", "false", "no", "off"):
        return None
    return os.environ.get("DATA_GOV_IN_SAMPLE_KEY", PUBLIC_SAMPLE_KEY).strip() or None


def _fetch_live(commodity: str, state: str | None, key: str, limit: int, pages: int) -> tuple[list[dict], dict]:
    base = {"api-key": key, "format": "json", "limit": limit, "filters[commodity]": commodity}
    if state:
        base["filters[state.keyword]"] = state
    with ThreadPoolExecutor(max_workers=pages) as ex:
        results = list(ex.map(lambda i: get_json(RESOURCE_URL, {**base, "offset": i * limit}, ttl_s=6 * 3600, timeout_s=15),
                              range(pages)))
    records, total, src, age = [], None, "unavailable", None
    for data, m in results:
        recs = (data or {}).get("records") or []
        records += recs
        if recs:
            src = "live" if m["source"] == "live" or src == "live" else m["source"]
            age = m["age_s"] if age is None else min(age, m["age_s"] or 0)
            total = (data or {}).get("total", total)
    if state:  # never show another state's mandis, even if the API ignored the filter
        records = [r for r in records if (r.get("state") or "").strip().lower() == state.lower()]
    seen, uniq = set(), []
    for r in records:  # pages can overlap when the dataset updates between requests
        k = (r.get("market"), r.get("variety"), r.get("arrival_date"), r.get("modal_price"))
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    if not uniq:
        src = "unavailable"
    return uniq, {"source": src, "age_s": age, "total_available": total if uniq else None, "requests": pages}


def haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def _snapshot(commodity: str, state: str | None) -> list[dict]:
    try:
        snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [r for r in snap["records"] if r["commodity"] == commodity and (not state or r["state"] == state)]


def fetch_prices(crop: str, state: str | None, limit: int = 100) -> tuple[list[dict], dict]:
    commodity = COMMODITY.get(crop)
    if not commodity:
        raise ValueError(f"no mandi commodity mapping for '{crop}'")
    meta = {"source": "unavailable", "commodity": commodity}
    records: list[dict] = []
    if api_key():
        records, m = _fetch_live(commodity, state, api_key(), limit, 1)
        meta.update(m, provider="data.gov.in (Agmarknet)", key_type="own")
    elif sample_key():
        records, m = _fetch_live(commodity, state, sample_key(), 10, SAMPLE_PAGES)
        meta.update(m, provider="data.gov.in (Agmarknet) — public sample key", key_type="public_sample")
    if not records:
        records = _snapshot(commodity, state)
        if records:
            meta.pop("total_available", None)
            meta.update(source="snapshot", provider="data.gov.in (Agmarknet) — saved snapshot, not live",
                        snapshot_date=json.loads(SNAPSHOT.read_text())["fetched"])
    out = []
    for r in records:
        try:
            modal = float(r["modal_price"])
        except (KeyError, TypeError, ValueError):
            continue
        if modal <= 0:
            continue
        out.append({"state": r.get("state"), "district": r.get("district"), "market": r.get("market"),
                    "variety": r.get("variety"), "grade": r.get("grade"), "arrival_date": r.get("arrival_date"),
                    "min_price": float(r.get("min_price") or modal), "max_price": float(r.get("max_price") or modal),
                    "modal_price": modal})
    return out, meta


WIDENED_MAX_KM = 800


def best_markets(crop: str, state: str | None, farm_location: str | None, quantity_qtl: float = 10.0,
                 transport_rs_per_qtl_km: float = DEFAULT_TRANSPORT_RS_PER_QTL_KM,
                 market_charges_pct: float = DEFAULT_MARKET_CHARGES_PCT) -> dict:
    import time
    t0 = time.perf_counter()
    rows, meta = fetch_prices(crop, state)
    asked_state = state
    if state and not rows:
        # No mandi in this state reported this crop recently: show all-India prices (clearly labelled)
        # instead of a dead end. Distances are still measured from the farm.
        rows, meta = fetch_prices(crop, None)
        if rows:
            meta["fallback_from_state"] = state
            state = None
    t_fetch = round((time.perf_counter() - t0) * 1000, 1)
    c = catalog.crops().get(crop, {})
    msp = c.get("price_qtl") if c.get("price_basis", "").startswith(("MSP", "FRP")) else None
    t0 = time.perf_counter()
    origin = geocode(farm_location) if farm_location else None
    # De-duplicate per market (keep the best modal across varieties/grades)
    by_market: dict[str, dict] = {}
    for r in rows:
        k = f"{r['market']}|{r['district']}"
        if k not in by_market or r["modal_price"] > by_market[k]["modal_price"]:
            by_market[k] = r
    markets = sorted(by_market.values(), key=lambda r: -r["modal_price"])
    if len(markets) >= 5:  # drop obvious reporting slips (e.g. ₹0.5/qtl) that distort min / best
        med = sorted(m["modal_price"] for m in markets)[len(markets) // 2]
        markets = [m for m in markets if m["modal_price"] >= 0.2 * med]
    for m in markets:
        m["distance_km"] = None
    if origin:
        def locate(m: dict):
            name = m["market"].replace(" APMC", "").replace("(F&V)", "").strip()
            return geocode(f"{name}, {m['district']}, {m['state']}") or geocode(f"{m['district']}, {m['state']}")

        # Geocoding is network-bound (~0.8 s per cold lookup): run lookups concurrently (bench/features_bench.py).
        with ThreadPoolExecutor(max_workers=GEOCODE_WORKERS) as pool:
            locs = list(pool.map(locate, markets[:MAX_GEOCODED_MARKETS]))
        for m, loc in zip(markets, locs):
            if loc:
                m["distance_km"] = round(haversine_km((origin["lat"], origin["lon"]), (loc["lat"], loc["lon"])) * ROAD_FACTOR)
    t_geo = round((time.perf_counter() - t0) * 1000, 1)
    for m in markets:
        transport = (m["distance_km"] or 0) * transport_rs_per_qtl_km
        charges = m["modal_price"] * market_charges_pct / 100
        m["transport_per_qtl"] = round(transport)
        m["charges_per_qtl"] = round(charges)
        m["net_per_qtl"] = round(m["modal_price"] - transport - charges)
        m["net_total"] = round(m["net_per_qtl"] * quantity_qtl)
        m["below_msp"] = bool(msp and m["modal_price"] < msp)
    pool_for_rank = markets
    if meta.get("fallback_from_state"):
        near = [m for m in markets if m["distance_km"] is not None and m["distance_km"] <= WIDENED_MAX_KM]
        pool_for_rank = near + [m for m in markets if m not in near] if near else markets
    widened = bool(meta.get("fallback_from_state"))
    ranked = sorted(pool_for_rank, key=lambda r: (
        widened and not (r["distance_km"] is not None and r["distance_km"] <= WIDENED_MAX_KM),
        r["distance_km"] is None, -r["net_per_qtl"]))
    best = ranked[0] if ranked else None
    nearest = min((m for m in markets if m["distance_km"] is not None), key=lambda m: m["distance_km"], default=None)
    insight = None
    if best and nearest and best is not nearest:
        gain = (best["net_per_qtl"] - nearest["net_per_qtl"]) * quantity_qtl
        if gain > 0:
            insight = (f"Selling {quantity_qtl:g} qtl at {best['market']} instead of the nearest mandi "
                       f"({nearest['market']}) earns about ₹{gain:,.0f} more after transport.")
    prices = [m["modal_price"] for m in markets]
    src = meta.get("source")
    located = sum(1 for m in markets if m["distance_km"] is not None)
    trace = [
        {"step": "fetch", "label": ("Fetched today's prices from data.gov.in (Agmarknet)" if src in ("live", "cache", "stale_cache")
                                    else "Used the saved Agmarknet snapshot" if src == "snapshot" else "No recent price reports found"),
         "detail": f"{len(rows)} price reports" + (f" of {meta['total_available']} for {meta['commodity']}"
                                                   if meta.get("total_available") else "") + (f" in {state}" if state else " across India")
                   + (f" · {meta['requests']} API requests" if meta.get("requests") else ""),
         "source": src, "ms": t_fetch},
        *([{"step": "widen", "label": f"No recent reports from {asked_state}, so compared mandis across India",
            "detail": "nearest mandis ranked first by money in hand", "ms": 0.0}] if meta.get("fallback_from_state") else []),
        {"step": "dedupe", "label": f"Grouped into {len(markets)} mandis", "detail": "best grade per mandi", "ms": 0.0},
        {"step": "distance", "label": "Measured road distance from your farm" if origin else "Distance skipped",
         "detail": f"{located} of {min(len(markets), MAX_GEOCODED_MARKETS)} mandis located (OpenStreetMap / Open-Meteo geocoding)"
                   if origin else "add your district in Settings → My farm to rank by distance", "ms": t_geo},
        {"step": "rank", "label": "Ranked by money in your hand",
         "detail": f"price − transport (₹{transport_rs_per_qtl_km:g}/qtl/km × road factor {ROAD_FACTOR}) − {market_charges_pct:g}% charges",
         "ms": 0.0},
    ]
    return {
        "trace": trace,
        "crop": crop, "commodity": meta["commodity"], "state": state, "requested_state": asked_state, "quantity_qtl": quantity_qtl,
        "origin": origin, "msp": msp, "msp_basis": c.get("price_basis") if msp else None,
        "markets": ranked[:20], "best": best, "nearest": nearest, "insight": insight,
        "summary": {"count": len(markets), "min": min(prices) if prices else None, "max": max(prices) if prices else None,
                    "median": sorted(prices)[len(prices) // 2] if prices else None},
        "assumptions": {"transport_rs_per_qtl_km": transport_rs_per_qtl_km, "market_charges_pct": market_charges_pct,
                        "road_factor": ROAD_FACTOR},
        "data": {**meta, "retrieved_at": datetime.now().isoformat(timespec="seconds")},
        "msp_tip": ("Mandi prices are below MSP — check if a government procurement centre (FCI/NAFED/state agency) "
                    "is buying near you.") if any(m["below_msp"] for m in markets) else None,
    }
