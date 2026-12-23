"""Plan / Grow / Sell / Livestock features. No network: Open-Meteo and data.gov.in are faked."""

import os
from datetime import date, timedelta

os.environ["GEMINI_ENABLED"] = "false"
os.environ["TRANSLATION_ENABLED"] = "false"

import pytest
from fastapi.testclient import TestClient

from src.api import hardening
from src.api.main import app
from src.api.security import issue_token
from src.farm_cycle import (
    catalog,
    market,
    planner,
    schemes,
    weather,
)
from src.zone3_memory.db import engine, farm_memory


def _day(i, **kw):
    d = {"date": f"2026-12-{23 + i:02d}", "tmax": 22.0, "tmin": 10.0, "rain_mm": 0.0, "rain_prob": 5,
         "wind_kmh": 6.0, "et0_mm": 2.0, "rh": 60}
    d.update(kw)
    return d


@pytest.fixture()
def client(tmp_path, monkeypatch):
    hardening.reset_all_limiters()
    monkeypatch.setattr(farm_memory, "DEFAULT_DB_PATH", tmp_path / "farm.db")
    farm_memory.init_db()
    with engine.connect() as conn:
        conn.execute("INSERT INTO farm (farm_id, phone, farmer_name, location) VALUES (?,?,?,?)",
                     ("F1", "9876500010", "Farmer F1", "Agra"))
        conn.execute("INSERT INTO farm (farm_id, phone, farmer_name, location) VALUES (?,?,?,?)",
                     ("F2", "9876500020", "Farmer F2", "Agra"))
    monkeypatch.setattr(weather, "geocode", lambda place: {"name": place, "state": "Uttar Pradesh", "district": place,
                                                          "lat": 27.18, "lon": 78.01} if place else None)
    return TestClient(app)


def auth(fid="F1"):
    return {"Authorization": f"Bearer {issue_token({'typ': 'session', 'sub': fid})}"}


# --- weather advisories ----------------------------------------------------------------------------

def test_weather_advisories_fire_on_thresholds():
    days = [_day(0), _day(1, rain_mm=60, rain_prob=90), _day(2, tmax=42, rh=50), _day(3, tmin=2),
            _day(4, rh=90, tmax=24, tmin=14), _day(5, rh=90, tmax=24, tmin=14), _day(6, wind_kmh=25)]
    kinds = {a["kind"] for a in weather.advisories(days)}
    assert {"spray_window", "heavy_rain", "heat", "frost", "disease_risk", "livestock_heat"} <= kinds
    spray = next(a for a in weather.advisories(days) if a["kind"] == "spray_window")
    assert "2026-12-24" not in spray["dates"] and "2026-12-29" not in spray["dates"]  # rain day and windy day


def test_irrigation_deficit_uses_et0_minus_rain():
    dry = [_day(i, et0_mm=5.0) for i in range(7)]
    wet = [_day(i, et0_mm=5.0, rain_mm=6.0) for i in range(7)]
    assert next(a for a in weather.advisories(dry) if a["kind"] == "irrigation")["deficit_mm"] == 35.0
    assert next(a for a in weather.advisories(wet) if a["kind"] == "irrigation")["severity"] == "info"


def test_thi_matches_reference_formula():
    assert weather.thi(35, 60) == pytest.approx(86.9, abs=0.1)  # (1.8T+32) - (0.55-0.0055RH)(1.8T-26)


# --- planner ---------------------------------------------------------------------------------------

def test_planner_filters_by_season_and_explains():
    r = planner.recommend("Punjab", "rabi", "assured", 2)
    keys = [c["key"] for c in r["recommendations"]]
    assert keys and all("rabi" in catalog.crops()[k]["seasons"] for k in keys)
    assert "wheat" in keys
    top = r["recommendations"][0]
    assert top["reasons"] and top["economics"]["net_total_low"] < top["economics"]["net_total_high"]


def test_planner_penalises_high_water_crop_when_rainfed():
    rain = {c["key"]: c["score"] for c in planner.recommend("Uttar Pradesh", "kharif", "rainfed", top_k=20)["recommendations"]}
    wet = {c["key"]: c["score"] for c in planner.recommend("Uttar Pradesh", "kharif", "assured", top_k=20)["recommendations"]}
    assert rain["paddy"] < wet["paddy"]
    assert rain["bajra"] >= rain["paddy"]


def test_planner_perishable_risk_flag():
    r = planner.recommend("Maharashtra", "rabi", "assured", top_k=20)
    onion = next(c for c in r["recommendations"] if c["key"] == "onion")
    assert any("perishable" in x for x in onion["risks"])


# --- schemes ---------------------------------------------------------------------------------------

def test_schemes_rules_eligible_maybe_and_excluded():
    small = schemes.match({"owns_land": True, "land_acres": 2, "age": 30, "grows_crops": True,
                           "income_tax_payer": False, "govt_employee": False, "has_livestock": True, "irrigation": "limited"})
    ids = {s["id"] for s in small["eligible"]}
    assert {"pm_kisan", "pm_kmy", "pmfby", "kcc", "nadcp", "pmksy_pdmc"} <= ids
    taxpayer = schemes.match({"owns_land": True, "income_tax_payer": True, "govt_employee": False, "grows_crops": True})
    assert "pm_kisan" in {s["id"] for s in taxpayer["not_eligible"]}
    unknown = schemes.match({"grows_crops": True})
    assert "pm_kisan" in {s["id"] for s in unknown["maybe"]}  # missing info -> ask, never exclude
    old = schemes.match({"owns_land": True, "land_acres": 2, "age": 55})
    assert "pm_kmy" in {s["id"] for s in old["not_eligible"]}


# --- tracker ---------------------------------------------------------------------------------------

def test_tracker_stage_tasks_and_ownership(client):
    sown = (date.today() - timedelta(days=45)).isoformat()
    r = client.post("/api/v1/tracker", json={"crop": "wheat", "sowing_date": sown, "area_acres": 2}, headers=auth())
    assert r.status_code == 201, r.text
    plan = r.json()
    assert plan["day"] == 45 and plan["stage"] == "Top-dress nitrogen"
    overdue = [t for t in plan["tasks"] if t["state"] == "overdue"]
    assert {t["key"] for t in overdue} >= {"seed_treat", "cri_irrigation"}
    pid = plan["plan_id"]
    assert client.put(f"/api/v1/tracker/{pid}/tasks/cri_irrigation", json={"done": True}, headers=auth()).status_code == 200
    again = client.get("/api/v1/tracker", headers=auth()).json()["plans"][0]
    assert next(t for t in again["tasks"] if t["key"] == "cri_irrigation")["state"] == "done"
    # another farmer cannot touch it
    assert client.put(f"/api/v1/tracker/{pid}/tasks/weed_check", json={"done": True}, headers=auth("F2")).status_code == 404
    assert client.get("/api/v1/tracker", headers=auth("F2")).json()["plans"] == []
    assert client.put(f"/api/v1/tracker/{pid}/status", json={"status": "harvested"}, headers=auth()).status_code == 200
    assert client.get("/api/v1/tracker", headers=auth()).json()["plans"] == []


def test_tracker_rejects_unknown_crop_and_far_dates(client):
    assert client.post("/api/v1/tracker", json={"crop": "dragonfruit", "sowing_date": date.today().isoformat()},
                       headers=auth()).status_code == 422
    far = (date.today() + timedelta(days=200)).isoformat()
    assert client.post("/api/v1/tracker", json={"crop": "wheat", "sowing_date": far}, headers=auth()).status_code == 422


# --- livestock -------------------------------------------------------------------------------------

def test_livestock_reminders_from_events(client):
    r = client.post("/api/v1/livestock", json={"species": "cattle", "tag": "GIR-1"}, headers=auth())
    aid = r.json()["animal_id"]
    herd = client.get("/api/v1/livestock", headers=auth()).json()
    assert all(x["state"] == "due" for x in herd["animals"][0]["reminders"])  # nothing recorded yet
    old = (date.today() - timedelta(days=200)).isoformat()
    recent = (date.today() - timedelta(days=10)).isoformat()
    client.post(f"/api/v1/livestock/{aid}/events", json={"event_type": "fmd_vaccine", "event_date": old}, headers=auth())
    client.post(f"/api/v1/livestock/{aid}/events", json={"event_type": "deworming", "event_date": recent}, headers=auth())
    rem = {x["key"]: x for x in client.get("/api/v1/livestock", headers=auth()).json()["animals"][0]["reminders"]}
    assert rem["fmd_vaccine"]["state"] == "overdue"
    assert rem["deworming"]["state"] == "ok"
    assert client.post(f"/api/v1/livestock/{aid}/events", json={"event_type": "deworming", "event_date": recent},
                       headers=auth("F2")).status_code == 404
    future = (date.today() + timedelta(days=3)).isoformat()
    assert client.post(f"/api/v1/livestock/{aid}/events", json={"event_type": "deworming", "event_date": future},
                       headers=auth()).status_code == 422
    assert client.delete(f"/api/v1/livestock/{aid}", headers=auth()).status_code == 200
    assert client.post("/api/v1/livestock", json={"species": "dragon"}, headers=auth()).status_code == 422


# --- market ----------------------------------------------------------------------------------------

def test_market_ranks_by_net_price_not_headline_price(monkeypatch):
    rows = [{"state": "Uttar Pradesh", "district": "Far", "market": "Far APMC", "modal_price": 1300, "min_price": 1200, "max_price": 1400},
            {"state": "Uttar Pradesh", "district": "Near", "market": "Near APMC", "modal_price": 1200, "min_price": 1100, "max_price": 1250}]
    monkeypatch.setattr(market, "fetch_prices", lambda crop, state, limit=100: (
        [{**r, "variety": None, "grade": None, "arrival_date": "23/12/2026"} for r in rows], {"source": "live", "commodity": "Potato"}))
    coords = {"Agra": (27.18, 78.01), "Far": (29.0, 80.5), "Near": (27.3, 78.1)}
    monkeypatch.setattr(market, "geocode", lambda p: (lambda k: {"lat": coords[k][0], "lon": coords[k][1]} if k else None)(  # noqa: PLC3002
        next((k for k in coords if p and p.startswith(k)), None)))
    r = market.best_markets("potato", "Uttar Pradesh", "Agra", quantity_qtl=10, transport_rs_per_qtl_km=1.0)
    assert r["best"]["market"] == "Near APMC"  # 100 ₹ higher price is eaten by ~400 km transport
    assert r["markets"][0]["net_per_qtl"] > r["markets"][1]["net_per_qtl"]


def test_market_msp_flag_and_snapshot_fallback(monkeypatch):
    monkeypatch.delenv("DATA_GOV_IN_API_KEY", raising=False)
    r = market.best_markets("wheat", "Uttar Pradesh", None)
    assert r["data"]["source"] == "snapshot" and r["msp"] == 2585
    assert r["markets"], "snapshot should contain UP wheat records"
    assert all(m["below_msp"] == (m["modal_price"] < 2585) for m in r["markets"])


def test_market_api_validation(client):
    assert client.get("/api/v1/market/prices?crop=gold", headers=auth()).status_code == 422
    assert client.get("/api/v1/market/prices?crop=wheat&state=Atlantis", headers=auth()).status_code == 422


def test_endpoints_require_auth(client):
    for path in ("/api/v1/tracker", "/api/v1/livestock", "/api/v1/weather", "/api/v1/market/prices?crop=wheat"):
        assert client.get(path).status_code == 401


def test_catalog_lists_states_crops_species(client):
    c = client.get("/api/v1/catalog").json()
    assert "Punjab" in c["states"] and any(x["key"] == "wheat" for x in c["crops"]) and "goat" in c["species"]
