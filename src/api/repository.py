"""
Read-side queries the API needs that zone3_memory does not expose yet.
Writes still go through zone3_memory.farm_memory / auth.
"""

from __future__ import annotations

import json

from src.zone3_memory.db import engine

PROFILE_FIELDS = ("district", "acres", "irrigation", "crops", "animals", "owns_land", "category", "is_woman", "language")


def _connect():
    return engine.connect()


def phone_exists(phone: str) -> bool:
    with _connect() as conn:
        return conn.execute("SELECT 1 FROM farm WHERE phone = ?", (phone,)).fetchone() is not None


def get_profile(farm_id: str) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT farm_id, phone, farmer_name, location, created_at FROM farm WHERE farm_id = ?",
            (farm_id,),
        ).fetchone()
    if not row:
        return None
    details = get_farm_details(farm_id)
    return {
        "farm_id": row["farm_id"],
        "phone": row["phone"],
        "name": row["farmer_name"],
        "region": row["location"],
        "created_at": row["created_at"],
        "details": details,
        "profile_complete": bool(row["location"] and details.get("district") and details.get("crops")),
    }


def _bool(v):
    return None if v is None else bool(v)


def get_farm_details(farm_id: str) -> dict:
    """Optional farm details (all keys present, None when not answered)."""
    with _connect() as conn:
        r = conn.execute("SELECT district, acres, irrigation, crops_json, animals_json, owns_land, category, is_woman, "
                         "language FROM farm_profile WHERE farm_id = ?", (farm_id,)).fetchone()
    if not r:
        return {k: None for k in PROFILE_FIELDS} | {"crops": [], "animals": {}}
    return {"district": r[0], "acres": r[1], "irrigation": r[2], "crops": json.loads(r[3]) if r[3] else [],
            "animals": json.loads(r[4]) if r[4] else {}, "owns_land": _bool(r[5]), "category": r[6],
            "is_woman": _bool(r[7]), "language": r[8]}


def update_farm_details(farm_id: str, changes: dict) -> dict:
    """Merge `changes` (only PROFILE_FIELDS) into the farm's details; returns the new details."""
    cur = get_farm_details(farm_id)
    cur.update({k: v for k, v in changes.items() if k in PROFILE_FIELDS})
    row = (farm_id, cur["district"], cur["acres"], cur["irrigation"], json.dumps(cur["crops"] or []),
           json.dumps(cur["animals"] or {}), None if cur["owns_land"] is None else int(cur["owns_land"]),
           cur["category"], None if cur["is_woman"] is None else int(cur["is_woman"]), cur["language"])
    with _connect() as conn:
        conn.execute(
            "INSERT INTO farm_profile (farm_id, district, acres, irrigation, crops_json, animals_json, owns_land, category, "
            "is_woman, language) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (farm_id) DO UPDATE SET "
            "district = excluded.district, acres = excluded.acres, irrigation = excluded.irrigation, "
            "crops_json = excluded.crops_json, animals_json = excluded.animals_json, owns_land = excluded.owns_land, "
            "category = excluded.category, is_woman = excluded.is_woman, language = excluded.language", row)
    return cur


def location_query(profile: dict | None) -> str | None:
    """Best place string for geocoding: "district, state" when both are known, else whichever is set."""
    if not profile:
        return None
    district = (profile.get("details") or {}).get("district")
    state = profile.get("region")
    if district and state and state.lower() not in district.lower():
        return f"{district}, {state}"
    return district or state


_HISTORY_SQL = """
    SELECT o.observation_id, o.created_at, o.domain, o.route, o.visual_confidence,
           o.image_prediction, o.farmer_text,
           d.condition, d.certainty, d.final_confidence,
           a.summary, a.source, a.actions_json, a.warning
    FROM observations o
    JOIN diagnoses d ON o.observation_id = d.observation_id
    LEFT JOIN advisories a ON d.diagnosis_id = a.diagnosis_id
    WHERE o.farm_id = ?
"""


def list_history(farm_id: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            _HISTORY_SQL + " ORDER BY o.created_at DESC, o.observation_id DESC", (farm_id,)
        ).fetchall()
    return [dict(r) for r in rows]


def get_history_item(farm_id: str, observation_id: int) -> dict | None:
    with _connect() as conn:
        row = conn.execute(_HISTORY_SQL + " AND o.observation_id = ?", (farm_id, observation_id)).fetchone()
    return dict(row) if row else None


def observation_belongs_to(farm_id: str, observation_id: int) -> bool:
    with _connect() as conn:
        return conn.execute(
            "SELECT 1 FROM observations WHERE farm_id = ? AND observation_id = ?", (farm_id, observation_id)
        ).fetchone() is not None
