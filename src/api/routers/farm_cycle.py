"""Farm-cycle endpoints: Plan (crop planner, schemes) -> Grow (tracker, weather) -> Sell (mandi) + livestock care."""

from __future__ import annotations

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from src.api import repository
from src.api.security import current_farm_id
from src.farm_cycle import (
    catalog,
    livestock,
    market,
    planner,
    schemes,
    search,
    tracker,
    weather,
)

router = APIRouter(tags=["farm-cycle"])

Season = Literal["kharif", "rabi", "zaid"]
Irrigation = Literal["rainfed", "limited", "assured"]


def _region(farm_id: str) -> str | None:
    return (repository.get_profile(farm_id) or {}).get("region")


def _place(farm_id: str) -> str | None:
    """Most precise location we know: "District, State" when the farm profile has a district."""
    prof = repository.get_profile(farm_id) or {}
    district, region = (prof.get("details") or {}).get("district"), prof.get("region")
    if district and region and district.lower() not in region.lower():
        return f"{district}, {region}"
    return region or district


@router.get("/catalog")
def get_catalog() -> dict:
    return {"states": catalog.INDIAN_STATES, "current_season": catalog.season_for_month(date.today().month),
            "crops": [{"key": k, "name": c["name"], "name_hi": c.get("name_hi"), "seasons": c["seasons"],
                       "has_market": k in market.COMMODITY} for k, c in catalog.crops().items()],
            "species": livestock.species_list()}


# ---- Weather -------------------------------------------------------------------------------------

@router.get("/weather")
async def get_weather(place: str | None = Query(None, max_length=120), farm_id: str = Depends(current_farm_id)) -> dict:
    where = place or _region(farm_id)
    if not where:
        raise HTTPException(422, "Set your village/district in Settings or pass ?place=")
    return await run_in_threadpool(weather.forecast, where)


# ---- Plan ----------------------------------------------------------------------------------------

class PlanQuery(BaseModel):
    state: str | None = Field(None, max_length=60)
    season: Season | None = None
    irrigation: Irrigation = "limited"
    acres: float = Field(1.0, gt=0, le=500)
    has_storage: bool = False
    use_weather: bool = True


@router.post("/plan/recommend")
async def recommend(body: PlanQuery, farm_id: str = Depends(current_farm_id)) -> dict:
    if body.state and body.state not in catalog.INDIAN_STATES:
        raise HTTPException(422, "Unknown state")
    temp = None
    region = _region(farm_id)
    current = catalog.season_for_month(date.today().month)
    if body.use_weather and region and (body.season in (None, current)):
        w = await run_in_threadpool(weather.forecast, region)
        if w["available"]:
            temp = round(sum((d["tmax"] + d["tmin"]) / 2 for d in w["days"]) / len(w["days"]), 1)
    return planner.recommend(body.state, body.season, body.irrigation, body.acres, temp, body.has_storage)


class PlanSearch(PlanQuery):
    q: str = Field("", max_length=200)


@router.post("/plan/search")
async def plan_search(body: PlanSearch, farm_id: str = Depends(current_farm_id)) -> dict:
    """Free-text crop search ("kam paani wali fasal 2 acre") or, with an empty q, suggestions from the profile."""
    import time
    if body.state and body.state not in catalog.INDIAN_STATES:
        raise HTTPException(422, "Unknown state")
    place = _place(farm_id)
    temp, wmeta = None, None
    if body.use_weather and place:
        t0 = time.perf_counter()
        w = await run_in_threadpool(weather.forecast, place)
        wmeta = {"place": place, "source": w.get("data_source"), "ms": round((time.perf_counter() - t0) * 1000, 1)}
        if w["available"]:
            temp = round(sum((d["tmax"] + d["tmin"]) / 2 for d in w["days"]) / len(w["days"]), 1)
    base = body.model_dump(exclude={"q", "use_weather"})
    out = await run_in_threadpool(search.plan, body.q, base, temp, wmeta)
    current = catalog.season_for_month(date.today().month)
    if out["season"] != current:  # forecast temperature only describes the current season
        out["mean_temp_c"] = None
    return out


class SchemeProfile(BaseModel):
    owns_land: bool | None = None
    land_acres: float | None = Field(None, ge=0, le=10000)
    age: int | None = Field(None, ge=10, le=110)
    grows_crops: bool | None = True
    has_livestock: bool | None = None
    income_tax_payer: bool | None = None
    govt_employee: bool | None = None
    irrigation: Irrigation | None = None


@router.post("/schemes/match")
def match_schemes(body: SchemeProfile, _: str = Depends(current_farm_id)) -> dict:
    return schemes.match(body.model_dump())


class SchemeSearch(SchemeProfile):
    q: str = Field("", max_length=200)


@router.post("/schemes/search")
async def search_schemes(body: SchemeSearch, _: str = Depends(current_farm_id)) -> dict:
    """Free-text scheme search ("loan for tractor", "pashu bima") ranked by relevance, then by eligibility."""
    return await run_in_threadpool(search.schemes_search, body.q, body.model_dump(exclude={"q"}))


# ---- Grow: season tracker ------------------------------------------------------------------------

class NewPlan(BaseModel):
    crop: str = Field(min_length=2, max_length=30)
    sowing_date: date
    area_acres: float | None = Field(None, gt=0, le=500)


class TaskTick(BaseModel):
    done: bool = True


class PlanStatus(BaseModel):
    status: Literal["active", "harvested", "abandoned"]


@router.get("/tracker")
def list_tracker(farm_id: str = Depends(current_farm_id)) -> dict:
    return {"plans": tracker.list_plans(farm_id)}


@router.post("/tracker", status_code=201)
def create_tracker(body: NewPlan, farm_id: str = Depends(current_farm_id)) -> dict:
    try:
        plan_id = tracker.create_plan(farm_id, body.crop, body.sowing_date.isoformat(), body.area_acres)
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    return next(p for p in tracker.list_plans(farm_id) if p["plan_id"] == plan_id)


@router.put("/tracker/{plan_id}/tasks/{task_key}")
def tick_task(plan_id: int, task_key: str, body: TaskTick, farm_id: str = Depends(current_farm_id)) -> dict:
    if len(task_key) > 40 or not tracker.set_task(farm_id, plan_id, task_key, body.done):
        raise HTTPException(404, "Plan not found")
    return {"ok": True}


@router.put("/tracker/{plan_id}/status")
def plan_status(plan_id: int, body: PlanStatus, farm_id: str = Depends(current_farm_id)) -> dict:
    if not tracker.set_status(farm_id, plan_id, body.status):
        raise HTTPException(404, "Plan not found")
    return {"ok": True}


# ---- Sell: mandi prices --------------------------------------------------------------------------

@router.get("/market/prices")
async def market_prices(crop: str = Query(..., max_length=30), state: str | None = Query(None, max_length=60),
                        quantity_qtl: float = Query(10, gt=0, le=10000),
                        transport_rs_per_qtl_km: float = Query(market.DEFAULT_TRANSPORT_RS_PER_QTL_KM, ge=0, le=50),
                        market_charges_pct: float = Query(market.DEFAULT_MARKET_CHARGES_PCT, ge=0, le=20),
                        farm_id: str = Depends(current_farm_id)) -> dict:
    if crop not in market.COMMODITY:
        raise HTTPException(422, "No mandi data for this crop")
    if state and state not in catalog.INDIAN_STATES:
        raise HTTPException(422, "Unknown state")
    return await run_in_threadpool(market.best_markets, crop, state, _place(farm_id), quantity_qtl,
                                   transport_rs_per_qtl_km, market_charges_pct)


@router.get("/market/search")
async def market_search(q: str = Query(..., min_length=1, max_length=200), state: str | None = Query(None, max_length=60),
                        quantity_qtl: float = Query(10, gt=0, le=10000),
                        transport_rs_per_qtl_km: float = Query(market.DEFAULT_TRANSPORT_RS_PER_QTL_KM, ge=0, le=50),
                        farm_id: str = Depends(current_farm_id)) -> dict:
    """Free text ("onion price in Nashik 40 quintal") -> crop / state / quantity -> the same ranked mandi search."""
    import time
    t0 = time.perf_counter()
    u = await run_in_threadpool(search.market_query, q)
    understand_ms = round((time.perf_counter() - t0) * 1000, 1)
    if not u["crop"]:
        raise HTTPException(422, "Which crop? Try: wheat, onion, potato, tomato, mustard, cotton, soybean, paddy…")
    st = u["state"] or (state if state in catalog.INDIAN_STATES else None)
    out = await run_in_threadpool(market.best_markets, u["crop"], st, _place(farm_id), u["quantity_qtl"] or quantity_qtl,
                                  transport_rs_per_qtl_km)
    out["trace"] = [{"step": "understand", "label": "Understood your question", "detail": u["detail"],
                     "method": u["understood_by"], "ms": understand_ms}, *out["trace"]]
    out["query"] = q
    return out


# ---- Livestock care ------------------------------------------------------------------------------

class NewAnimal(BaseModel):
    species: str = Field(min_length=3, max_length=20)
    tag: str | None = Field(None, max_length=40)


class CareEvent(BaseModel):
    event_type: str = Field(min_length=3, max_length=40)
    event_date: date


@router.get("/livestock")
def get_herd(farm_id: str = Depends(current_farm_id)) -> dict:
    return livestock.herd(farm_id)


@router.post("/livestock", status_code=201)
def add_animal(body: NewAnimal, farm_id: str = Depends(current_farm_id)) -> dict:
    try:
        return {"animal_id": livestock.add_animal(farm_id, body.species, body.tag)}
    except ValueError as e:
        raise HTTPException(422, str(e)) from e


@router.post("/livestock/{animal_id}/events", status_code=201)
def add_event(animal_id: str, body: CareEvent, farm_id: str = Depends(current_farm_id)) -> dict:
    try:
        ok = livestock.record_event(farm_id, animal_id, body.event_type, body.event_date.isoformat())
    except ValueError as e:
        raise HTTPException(422, str(e)) from e
    if not ok:
        raise HTTPException(404, "Animal not found")
    return {"ok": True}


@router.delete("/livestock/{animal_id}")
def delete_animal(animal_id: str, farm_id: str = Depends(current_farm_id)) -> dict:
    if not livestock.remove_animal(farm_id, animal_id):
        raise HTTPException(404, "Animal not found")
    return {"ok": True}
