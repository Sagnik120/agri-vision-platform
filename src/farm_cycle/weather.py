"""
weather.py — 7-day farm weather + actionable advisories (Open-Meteo: free, keyless, non-commercial).

Turns raw forecast numbers into decisions a farmer acts on:
  spray window · irrigation need (ET0 − rain) · heavy rain · heat stress (crop + livestock THI) · frost ·
  fungal-disease risk (humid + mild for ≥2 days, the classic blight weather).
Thresholds are simple published rules of thumb, kept in one place so they can be tested and tuned.
"""

from __future__ import annotations

from src.farm_cycle.http import get_json

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

SPRAY_MAX_RAIN_MM = 1.0
SPRAY_MAX_RAIN_PROB = 40
SPRAY_MAX_WIND_KMH = 15
HEAVY_RAIN_MM = 50
HEAT_TMAX_C = 40
FROST_TMIN_C = 4
FUNGAL_RH = 85
FUNGAL_T = (15, 28)
THI_STRESS = 72  # livestock temperature-humidity index: >72 mild, >79 moderate, >89 severe


def _search(name: str, count: int) -> list[dict]:
    data, _ = get_json(GEOCODE_URL, {"name": name[:80], "count": count, "language": "en", "format": "json",
                                     "countryCode": "IN"}, ttl_s=30 * 86400)
    return (data or {}).get("results") or []


def geocode(place: str) -> dict | None:
    """Place name -> lat/lon (Open-Meteo geocoding, free). "Village, District, State" is resolved by searching the
    first part once (the API matches names only) and preferring the candidate whose district/state matches the
    other parts — one request instead of a doomed full-string query plus fallbacks, and fewer same-name mix-ups."""
    if not place or not place.strip():
        return None
    parts = [p.strip() for p in place.split(",") if p.strip()]
    res = _search(parts[0], 5 if len(parts) > 1 else 1)
    if len(parts) > 1 and res:
        hints = [h.lower() for h in parts[1:]]
        res = sorted(res, key=lambda r: -sum(any(h in (r.get(f) or "").lower() for f in ("admin1", "admin2", "admin3"))
                                             for h in hints))
    if not res and len(parts) > 1:
        res = _search(parts[-1], 1)
    if not res:
        return None
    r = res[0]
    return {"name": r.get("name"), "state": r.get("admin1"), "district": r.get("admin2"),
            "lat": r["latitude"], "lon": r["longitude"]}


def thi(temp_c: float, rh: float) -> float:
    """NRC (1971) temperature-humidity index used for dairy heat stress."""
    return round((1.8 * temp_c + 32) - (0.55 - 0.0055 * rh) * (1.8 * temp_c - 26), 1)


def advisories(days: list[dict]) -> list[dict]:
    out: list[dict] = []
    spray = [d["date"] for d in days if d["rain_mm"] < SPRAY_MAX_RAIN_MM
             and (d["rain_prob"] or 0) <= SPRAY_MAX_RAIN_PROB and d["wind_kmh"] < SPRAY_MAX_WIND_KMH]
    if spray:
        out.append({"kind": "spray_window", "severity": "info", "dates": spray[:3],
                    "message": f"Good days to spray (dry, low wind): {', '.join(spray[:3])}.",
                    "message_hi": f"छिड़काव के लिए अच्छे दिन (सूखा, कम हवा): {', '.join(spray[:3])}।"})
    else:
        out.append({"kind": "spray_window", "severity": "medium", "dates": [],
                    "message": "No good spray day this week (rain or wind) — sprays would wash off or drift.",
                    "message_hi": "इस हफ्ते छिड़काव के लिए अच्छा दिन नहीं (बारिश या तेज़ हवा) — दवा बह जाएगी या उड़ जाएगी।"})
    heavy = [d["date"] for d in days if d["rain_mm"] >= HEAVY_RAIN_MM]
    if heavy:
        out.append({"kind": "heavy_rain", "severity": "high", "dates": heavy,
                    "message": f"Heavy rain expected on {', '.join(heavy)}: clear drains, delay fertilizer and sprays, protect harvested produce.",
                    "message_hi": f"{', '.join(heavy)} को भारी बारिश की संभावना: नालियाँ साफ़ करें, खाद और छिड़काव टालें, कटी फसल ढककर रखें।"})
    week = days[:7]
    deficit = round(sum(d["et0_mm"] for d in week) - sum(d["rain_mm"] for d in week), 1)
    if deficit > 20:
        out.append({"kind": "irrigation", "severity": "medium", "deficit_mm": deficit,
                    "message": f"Crops will lose ~{deficit} mm more water than rain gives this week — plan irrigation.",
                    "message_hi": f"इस हफ्ते फसल को बारिश से लगभग {deficit} मिमी ज़्यादा पानी चाहिए — सिंचाई की योजना बनाएं।"})
    else:
        out.append({"kind": "irrigation", "severity": "info", "deficit_mm": deficit,
                    "message": "Rain roughly covers crop water use this week — avoid over-irrigating.",
                    "message_hi": "इस हफ्ते बारिश से फसल की पानी की ज़रूरत लगभग पूरी हो जाएगी — ज़्यादा सिंचाई न करें।"})
    hot = [d["date"] for d in days if d["tmax"] >= HEAT_TMAX_C]
    if hot:
        out.append({"kind": "heat", "severity": "high", "dates": hot,
                    "message": f"Heat stress on {', '.join(hot)} (≥{HEAT_TMAX_C}°C): irrigate in the evening, give animals shade and extra water.",
                    "message_hi": f"{', '.join(hot)} को तेज़ गर्मी (≥{HEAT_TMAX_C}°C): शाम को सिंचाई करें, पशुओं को छाया और ज़्यादा पानी दें।"})
    frost = [d["date"] for d in days if d["tmin"] <= FROST_TMIN_C]
    if frost:
        out.append({"kind": "frost", "severity": "high", "dates": frost,
                    "message": f"Frost risk on {', '.join(frost)}: light irrigation in the evening protects crops.",
                    "message_hi": f"{', '.join(frost)} को पाले का खतरा: शाम को हल्की सिंचाई फसल को बचाती है।"})
    run = best = 0
    for d in days:
        humid_mild = d["rh"] is not None and d["rh"] >= FUNGAL_RH and FUNGAL_T[0] <= (d["tmax"] + d["tmin"]) / 2 <= FUNGAL_T[1]
        run = run + 1 if humid_mild else 0
        best = max(best, run)
    if best >= 2:
        out.append({"kind": "disease_risk", "severity": "medium",
                    "message": "Humid, mild weather for 2+ days favours fungal disease (blight, mildew). Scout leaves and diagnose any spots early.",
                    "message_hi": "2+ दिन नमी और हल्का तापमान फफूंद रोग (झुलसा, चूर्णी) बढ़ाता है। पत्तियाँ देखते रहें और धब्बे दिखें तो जल्दी जाँच करें।"})
    stress = [d["date"] for d in days if d["rh"] is not None and thi(d["tmax"], d["rh"]) > THI_STRESS]
    if stress:
        out.append({"kind": "livestock_heat", "severity": "medium", "dates": stress[:3],
                    "message": "Animals may face heat stress (THI > 72): shade, fresh water, feed in cooler hours.",
                    "message_hi": "पशुओं को गर्मी का तनाव हो सकता है (THI > 72): छाया, ताज़ा पानी दें, ठंडे समय में चारा खिलाएं।"})
    return out


def forecast(place: str | None = None, lat: float | None = None, lon: float | None = None) -> dict:
    loc = {"name": place, "lat": lat, "lon": lon} if lat is not None and lon is not None else geocode(place or "")
    if not loc:
        return {"available": False, "reason": "location_not_found", "location": place}
    data, meta = get_json(FORECAST_URL, {
        "latitude": loc["lat"], "longitude": loc["lon"], "timezone": "Asia/Kolkata", "forecast_days": 7,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max,"
                 "wind_speed_10m_max,et0_fao_evapotranspiration,relative_humidity_2m_mean",
    }, ttl_s=3 * 3600)
    if not data or "daily" not in data:
        return {"available": False, "reason": "weather_unavailable", "location": loc}
    d = data["daily"]
    days = [{
        "date": d["time"][i], "tmax": d["temperature_2m_max"][i], "tmin": d["temperature_2m_min"][i],
        "rain_mm": d["precipitation_sum"][i] or 0.0, "rain_prob": (d.get("precipitation_probability_max") or [None] * 7)[i],
        "wind_kmh": d["wind_speed_10m_max"][i] or 0.0, "et0_mm": d["et0_fao_evapotranspiration"][i] or 0.0,
        "rh": (d.get("relative_humidity_2m_mean") or [None] * 7)[i],
    } for i in range(len(d["time"]))]
    return {"available": True, "location": loc, "days": days, "advisories": advisories(days),
            "data_source": meta["source"], "age_s": meta["age_s"], "provider": "Open-Meteo"}
