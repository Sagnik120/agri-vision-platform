"""
livestock.py — Herd register + preventive-care reminders (vaccination, deworming).

Reminder = last recorded event + schedule interval (data/livestock_care.json). Never-recorded care
shows as "due now" so a new animal immediately gets a checklist.
"""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from src.farm_cycle import catalog
from src.zone3_memory.db import engine

SOON_DAYS = 14


def species_list() -> list[str]:
    return list(catalog.livestock_care()["schedules"])


def add_animal(farm_id: str, species: str, tag: str | None) -> str:
    if species not in catalog.livestock_care()["schedules"]:
        raise ValueError(f"unsupported species '{species}'")
    animal_id = f"A-{uuid.uuid4().hex[:10]}"
    with engine.connect() as conn:
        conn.execute("INSERT INTO livestock (animal_id, farm_id, species, tag_number) VALUES (?, ?, ?, ?)",
                     (animal_id, farm_id, species, (tag or "").strip()[:40] or None))
    return animal_id


def _owned(conn, farm_id: str, animal_id: str) -> bool:
    return conn.execute("SELECT 1 FROM livestock WHERE animal_id = ? AND farm_id = ?", (animal_id, farm_id)).fetchone() is not None


def record_event(farm_id: str, animal_id: str, event_type: str, event_date: str) -> bool:
    d = date.fromisoformat(event_date)
    if d > date.today():
        raise ValueError("event_date cannot be in the future")
    with engine.connect() as conn:
        if not _owned(conn, farm_id, animal_id):
            return False
        conn.execute("INSERT INTO animal_events (animal_id, event_type, event_date) VALUES (?, ?, ?)",
                     (animal_id, event_type, d.isoformat()))
    return True


def remove_animal(farm_id: str, animal_id: str) -> bool:
    with engine.connect() as conn:
        if not _owned(conn, farm_id, animal_id):
            return False
        conn.execute("DELETE FROM animal_events WHERE animal_id = ?", (animal_id,))
        conn.execute("DELETE FROM livestock WHERE animal_id = ?", (animal_id,))
    return True


def reminders_for(species: str, last_done: dict[str, str], today: date | None = None) -> list[dict]:
    today = today or date.today()
    out = []
    for item in catalog.livestock_care()["schedules"].get(species, []):
        last = last_done.get(item["key"])
        due = date.fromisoformat(last) + timedelta(days=item["every_days"]) if last else today
        state = "overdue" if due < today else "due" if due <= today + timedelta(days=SOON_DAYS) else "ok"
        if not last:
            state = "due"
        out.append({**item, "last_done": last, "due_date": due.isoformat(), "state": state})
    order = {"overdue": 0, "due": 1, "ok": 2}
    return sorted(out, key=lambda r: (order[r["state"]], r["due_date"]))


def herd(farm_id: str) -> dict:
    with engine.connect() as conn:
        animals = conn.execute("SELECT animal_id, species, tag_number, created_at FROM livestock WHERE farm_id = ? ORDER BY created_at",
                               (farm_id,)).fetchall()
        result = []
        for a in animals:
            rows = conn.execute("SELECT event_type, MAX(event_date) FROM animal_events WHERE animal_id = ? GROUP BY event_type",
                                (a[0],)).fetchall()
            last = {r[0]: r[1] for r in rows}
            rem = reminders_for(a[1], last) if a[1] in catalog.livestock_care()["schedules"] else []
            result.append({"animal_id": a[0], "species": a[1], "tag": a[2], "created_at": a[3], "reminders": rem,
                           "attention": sum(1 for r in rem if r["state"] != "ok")})
    return {"animals": result, "species": species_list(), "helplines": catalog.livestock_care()["helplines"],
            "note": catalog.livestock_care()["meta"]["_note"]}
