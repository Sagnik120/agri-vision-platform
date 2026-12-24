"""
tracker.py — Season tracker: a sown crop -> stage, % done, this week's tasks, overdue tasks.

Tasks come from the crop calendar in data/crops.json (day offsets from sowing). Ticks are stored in
plan_task_done, so the farmer sees a personal checklist instead of a generic article.
"""

from __future__ import annotations

from datetime import date, timedelta

from src.farm_cycle import catalog
from src.zone3_memory.db import engine

UPCOMING_DAYS = 10


def _parse(d: str) -> date:
    return date.fromisoformat(d)


def create_plan(farm_id: str, crop: str, sowing_date: str, area_acres: float | None) -> int:
    if crop not in catalog.crops():
        raise ValueError(f"unknown crop '{crop}'")
    sown = _parse(sowing_date)
    if sown > date.today() + timedelta(days=60) or sown < date.today() - timedelta(days=400):
        raise ValueError("sowing_date must be within the last 400 days or the next 60 days")
    with engine.connect() as conn:
        return engine.insert_id(conn, "INSERT INTO crop_plans (farm_id, crop, area_acres, sowing_date) VALUES (?, ?, ?, ?)",
                                (farm_id, crop, area_acres, sown.isoformat()), "plan_id")


def _done(conn, plan_id: int) -> set[str]:
    return {r[0] for r in conn.execute("SELECT task_key FROM plan_task_done WHERE plan_id = ?", (plan_id,)).fetchall()}


def status(plan: dict, done: set[str], today: date | None = None) -> dict:
    today = today or date.today()
    c = catalog.crops()[plan["crop"]]
    sown = _parse(plan["sowing_date"])
    day = (today - sown).days
    tasks = []
    for s in c["stages"]:
        due = sown + timedelta(days=s["day"])
        state = "done" if s["key"] in done else ("overdue" if due < today - timedelta(days=3)
                                                 else "due" if due <= today + timedelta(days=UPCOMING_DAYS) else "later")
        tasks.append({**s, "due_date": due.isoformat(), "state": state})
    current = [s for s in c["stages"] if s["day"] <= max(day, 0)]
    return {
        "plan_id": plan["plan_id"], "crop": plan["crop"], "crop_name": c["name"], "crop_name_hi": c.get("name_hi"),
        "sowing_date": plan["sowing_date"], "area_acres": plan["area_acres"], "status": plan["status"],
        "day": day, "duration_days": c["duration_days"],
        "progress": max(0.0, min(1.0, day / c["duration_days"])),
        "stage": current[-1]["title"] if current else "Before sowing",
        "stage_hi": current[-1].get("title_hi") if current else "बुवाई से पहले",
        "harvest_date": (sown + timedelta(days=c["duration_days"])).isoformat(),
        "tasks": tasks,
        "due_now": [t for t in tasks if t["state"] in ("due", "overdue")],
    }


def list_plans(farm_id: str, include_closed: bool = False) -> list[dict]:
    sql = "SELECT plan_id, crop, area_acres, sowing_date, status FROM crop_plans WHERE farm_id = ?"
    if not include_closed:
        sql += " AND status = 'active'"
    with engine.connect() as conn:
        plans = [dict(zip(("plan_id", "crop", "area_acres", "sowing_date", "status"), tuple(r)))
                 for r in conn.execute(sql + " ORDER BY plan_id DESC", (farm_id,)).fetchall()]
        return [status(p, _done(conn, p["plan_id"])) for p in plans if p["crop"] in catalog.crops()]


def _owned(conn, farm_id: str, plan_id: int) -> bool:
    return conn.execute("SELECT 1 FROM crop_plans WHERE plan_id = ? AND farm_id = ?", (plan_id, farm_id)).fetchone() is not None


def set_task(farm_id: str, plan_id: int, task_key: str, done: bool) -> bool:
    with engine.connect() as conn:
        if not _owned(conn, farm_id, plan_id):
            return False
        if done:
            conn.execute("INSERT INTO plan_task_done (plan_id, task_key) VALUES (?, ?) ON CONFLICT DO NOTHING", (plan_id, task_key))
        else:
            conn.execute("DELETE FROM plan_task_done WHERE plan_id = ? AND task_key = ?", (plan_id, task_key))
    return True


def set_status(farm_id: str, plan_id: int, new_status: str) -> bool:
    with engine.connect() as conn:
        if not _owned(conn, farm_id, plan_id):
            return False
        conn.execute("UPDATE crop_plans SET status = ? WHERE plan_id = ?", (new_status, plan_id))
    return True
