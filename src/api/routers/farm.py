"""Farmer profile, farm context and dashboard stats."""

from __future__ import annotations

from collections import Counter
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from src.api import repository
from src.api.security import current_farm_id
from src.zone1_edge.context.farm_context import INDIAN_REGIONS
from src.zone3_memory.db import farm_memory

router = APIRouter(tags=["farm"])


class ProfileUpdate(BaseModel):
    region: str | None = None
    district: str | None = Field(None, max_length=80)
    acres: float | None = Field(None, gt=0, le=1000)
    irrigation: Literal["rainfed", "limited", "assured"] | None = None
    crops: list[str] | None = Field(None, max_length=10)
    animals: dict[str, int] | None = None
    owns_land: bool | None = None
    category: Literal["general", "obc", "sc", "st"] | None = None
    is_woman: bool | None = None
    language: Literal["en", "hi"] | None = None

    @field_validator("district")
    @classmethod
    def _district(cls, v: str | None) -> str | None:
        v = " ".join((v or "").split())
        return v or None

    @field_validator("crops")
    @classmethod
    def _crops(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        from src.farm_cycle import catalog
        known = catalog.crops()
        bad = [c for c in v if c not in known]
        if bad:
            raise ValueError(f"Unknown crop(s): {', '.join(bad)}")
        return list(dict.fromkeys(v))

    @field_validator("animals")
    @classmethod
    def _animals(cls, v: dict[str, int] | None) -> dict[str, int] | None:
        if v is None:
            return None
        from src.farm_cycle import livestock
        species = set(livestock.species_list())
        if any(k not in species for k in v) or any(not 0 <= n <= 5000 for n in v.values()):
            raise ValueError("Unknown animal type or count out of range.")
        return {k: n for k, n in v.items() if n > 0}


@router.get("/me")
def me(farm_id: str = Depends(current_farm_id)) -> dict:
    profile = repository.get_profile(farm_id)
    if not profile:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found.")
    return profile


@router.patch("/me")
def update_me(body: ProfileUpdate, farm_id: str = Depends(current_farm_id)) -> dict:
    if body.region is not None:
        if body.region not in INDIAN_REGIONS:
            raise HTTPException(422, "Unknown region.")
        farm_memory.update_farm_location(farm_id, body.region)
    changes = body.model_dump(exclude_unset=True, exclude={"region"})
    if changes:
        repository.update_farm_details(farm_id, changes)
    return me(farm_id)


@router.get("/stats")
def stats(farm_id: str = Depends(current_farm_id)) -> dict:
    rows = repository.list_history(farm_id)
    healthy = sum(1 for r in rows if "healthy" in (r["condition"] or "").lower())
    routes = Counter(r["route"] for r in rows)
    return {
        "total": len(rows),
        "crop": sum(1 for r in rows if r["domain"] == "crop"),
        "livestock": sum(1 for r in rows if r["domain"] == "livestock"),
        "healthy": healthy,
        "needs_attention": len(rows) - healthy,
        "offline": routes.get("local", 0),
        "cloud": routes.get("cloud", 0),
        "last_check_at": rows[0]["created_at"] if rows else None,
    }


@router.get("/today")
def today(farm_id: str = Depends(current_farm_id)) -> dict:
    """Everything the home screen needs that is fast (no network): personal tasks, reminders and ideas.

    Weather and mandi prices are slower (network) and are fetched by the page separately, so the
    home screen paints instantly and fills in.
    """
    from datetime import date

    from src.farm_cycle import catalog, livestock, market, planner, schemes, tracker
    from src.saathi.assistant import farm_context, scheme_profile

    profile = repository.get_profile(farm_id)
    if not profile:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account not found.")
    ctx = farm_context(farm_id)
    details = profile["details"]
    missing = [k for k, ok in (("region", profile.get("region")), ("district", details.get("district")),
                               ("crops", details.get("crops")), ("acres", details.get("acres")),
                               ("irrigation", details.get("irrigation"))) if not ok]
    plans = tracker.list_plans(farm_id)
    herd = livestock.herd(farm_id)
    due = [{"animal_id": a["animal_id"], "tag": a["tag"], "species": a["species"], **{k: r.get(k) for k in (
        "key", "title", "title_hi", "state", "due_date")}} for a in herd["animals"] for r in a["reminders"] if r["state"] != "ok"]
    rec = planner.recommend(ctx.get("state"), irrigation=ctx.get("irrigation") or "limited", acres=ctx.get("acres") or 1.0, top_k=3)
    m = schemes.match(scheme_profile(ctx))
    my_crops = list(dict.fromkeys([p["crop"] for p in plans] + list(details.get("crops") or [])))
    history = repository.list_history(farm_id)[:3]
    return {
        "name": profile.get("name"), "today": date.today().isoformat(), "season": catalog.season_for_month(date.today().month),
        "state": ctx.get("state"), "place": ctx.get("place"), "profile_complete": not missing, "missing": missing,
        "plans": [{k: p[k] for k in ("plan_id", "crop", "crop_name", "crop_name_hi", "day", "duration_days", "progress", "stage",
                                     "stage_hi", "harvest_date")} | {"due_now": p["due_now"][:3]} for p in plans],
        "animals": len(herd["animals"]), "animals_due": due[:6],
        "crop_ideas": [{k: r[k] for k in ("key", "name", "name_hi", "duration_days")} | {"net_per_acre": r["economics"]["net_per_acre"]}
                       for r in rec["recommendations"]],
        "schemes": [{k: s.get(k) for k in ("id", "name", "name_hi", "benefit", "benefit_hi", "url")} | {"sure": s in m["eligible"]}
                    for s in (m["eligible"] + m["maybe"])[:3]],
        "my_crops": [c for c in my_crops if c in market.COMMODITY][:4],
        "recent_checks": [{"id": r["observation_id"], "condition": r["condition"], "domain": r["domain"], "created_at": r["created_at"]}
                          for r in history],
    }
