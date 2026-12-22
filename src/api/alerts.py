"""Regional disease alerts for farmers (dashboard, /alerts page and the voice assistant briefing).

Three sources, merged and ranked by severity:
  1. admin   — broadcasts published from the admin portal (region_alerts table)
  2. outbreak — non-healthy diagnoses clustering in the farmer's region (all farms, anonymised)
  3. season  — a fixed seasonal watchlist so a new region still gets useful precautions

Precautions come from the offline knowledge base (local_advisories.json), never from an LLM,
so every sentence is already covered by the frontend's hand-written Hindi dictionary.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from src.api.diagnosis_service import clean_label
from src.zone1_edge.context.farm_context import infer_season
from src.zone1_edge.knowledge.label_aliases import normalize_condition
from src.zone1_edge.knowledge.local_advisory import _load_db
from src.zone3_memory.db import farm_memory

OUTBREAK_WINDOW_DAYS = 14
_SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2}

# Diseases worth watching each season (Indian cropping calendar). Keys are KB entries.
SEASON_WATCH = {
    "kharif": ["rice_blast", "lumpy_skin_disease", "maize_common_rust", "cotton_bollworm"],
    "rabi": ["wheat_rust", "potato_late_blight", "tomato_early_blight", "foot_and_mouth_disease"],
    "zaid": ["livestock_heat_stress", "tomato_early_blight", "mastitis_suspected"],
}
_LIVESTOCK_KEYS = {"lumpy_skin_disease", "foot_and_mouth_disease", "mastitis_suspected", "abnormal_temperature",
                   "poultry_avian_influenza", "poultry_newcastle_disease", "goat_peste_des_petits_ruminants",
                   "livestock_heat_stress", "livestock_ketosis"}


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(farm_memory.DEFAULT_DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace(" ", "T")).replace(tzinfo=timezone.utc)


def _now_sql() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def precautions(condition: str) -> dict:
    """KB precautions for a model label / condition name. Empty lists when the KB has no entry."""
    key = normalize_condition(condition)
    entry = _load_db().get(key)
    if not entry:
        return {"kb_key": None, "precautions": [], "watch_for": "", "safety_critical": False}
    steps = [entry.get("immediate_action", ""), entry.get("preventive_action", "")]
    return {
        "kb_key": key,
        "name": entry.get("condition_name"),
        "description": entry.get("description", ""),
        "precautions": [s for s in steps if s],
        "watch_for": entry.get("escalation_trigger", ""),
        "safety_critical": bool(entry.get("is_safety_critical")),
    }


# ---------------------------------------------------------------------------
# Admin broadcasts
# ---------------------------------------------------------------------------

def create_admin_alert(region: str | None, domain: str | None, severity: str, title: str, message: str,
                       title_hi: str | None = None, message_hi: str | None = None, days: int = 14) -> dict:
    expires = (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO region_alerts (region, domain, severity, title, message, title_hi, message_hi, expires_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (region or None, domain or None, severity, title, message, title_hi or None, message_hi or None, expires),
        )
        alert_id = cur.lastrowid
    return next(a for a in list_admin_alerts(include_expired=True) if a["id"] == alert_id)


def delete_admin_alert(alert_id: int) -> bool:
    with _connect() as conn:
        return conn.execute("DELETE FROM region_alerts WHERE alert_id = ?", (alert_id,)).rowcount > 0


def list_admin_alerts(include_expired: bool = False) -> list[dict]:
    sql = "SELECT * FROM region_alerts"
    params: tuple = ()
    if not include_expired:
        sql += " WHERE expires_at IS NULL OR expires_at > ?"
        params = (_now_sql(),)
    with _connect() as conn:
        rows = conn.execute(sql + " ORDER BY created_at DESC, alert_id DESC", params).fetchall()
    return [{
        "id": r["alert_id"], "region": r["region"], "domain": r["domain"], "severity": r["severity"],
        "title": r["title"], "message": r["message"], "title_hi": r["title_hi"], "message_hi": r["message_hi"],
        "expires_at": r["expires_at"], "created_at": r["created_at"],
    } for r in rows]


# ---------------------------------------------------------------------------
# Farmer view
# ---------------------------------------------------------------------------

def _outbreaks(region: str, now: datetime, farm_id: str | None = None) -> list[dict]:
    since = (now - timedelta(days=OUTBREAK_WINDOW_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
    with _connect() as conn:
        rows = conn.execute(
            """SELECT o.farm_id, o.domain, o.created_at, d.condition
               FROM observations o JOIN diagnoses d ON o.observation_id = d.observation_id
               JOIN farm f ON o.farm_id = f.farm_id
               WHERE f.location = ? AND o.created_at >= ?""",
            (region, since),
        ).fetchall()

    groups: dict[str, dict] = defaultdict(lambda: {"cases": 0, "farms": set(), "last_seen": None, "recent": 0})
    week = now - timedelta(days=7)
    for r in rows:
        name = clean_label(r["condition"])
        if "healthy" in name.lower() or name in ("Unknown", "mock disease"):
            continue
        g = groups[name]
        g.update(domain=r["domain"], raw=r["condition"])
        g["cases"] += 1
        g["farms"].add(r["farm_id"])
        g["recent"] += _parse(r["created_at"]) >= week
        g["last_seen"] = max(g["last_seen"] or r["created_at"], r["created_at"])

    out = []
    for name, g in groups.items():
        kb = precautions(g["raw"])
        farms = len(g["farms"])
        # A single farm's repeated photos are not an outbreak; several farms or a safety-critical disease are.
        severity = "high" if (farms >= 3 or (kb["safety_critical"] and farms >= 2)) else "medium" if farms >= 2 or g["recent"] >= 3 else "low"
        out.append({
            "id": f"outbreak:{name}",
            "source": "outbreak",
            "severity": severity,
            "condition": name,
            "domain": g["domain"],
            "region": region,
            "cases": g["cases"],
            "farms": farms,
            # Only the asking farmer's own checks: shown as "your farm", not "reported nearby".
            "own_farm_only": farm_id is not None and g["farms"] == {farm_id},
            "last_seen": g["last_seen"],
            "window_days": OUTBREAK_WINDOW_DAYS,
            **kb,
        })
    return out


def _seasonal(season: str, existing: set[str]) -> list[dict]:
    out = []
    for key in SEASON_WATCH.get(season, []):
        kb = precautions(key)
        if not kb["kb_key"] or kb["name"] in existing:
            continue
        out.append({
            "id": f"season:{key}",
            "source": "season",
            "severity": "low",
            "condition": kb["name"],
            "domain": "livestock" if key in _LIVESTOCK_KEYS else "crop",
            "season": season,
            **kb,
        })
    return out


def farmer_alerts(region: str | None, season: str | None = None, farm_id: str | None = None) -> dict:
    now = datetime.now(timezone.utc)
    season = season or infer_season()
    admin = [
        {"id": f"admin:{a['id']}", "source": "admin", **{k: v for k, v in a.items() if k != "id"}}
        for a in list_admin_alerts()
        if a["region"] in (None, "", region)
    ]
    outbreaks = _outbreaks(region, now, farm_id) if region else []
    seasonal = _seasonal(season, {o["condition"] for o in outbreaks})
    alerts = sorted(admin + outbreaks, key=lambda a: (_SEVERITY_RANK.get(a["severity"], 3), -a.get("cases", 0)))
    return {
        "region": region,
        "season": season,
        "generated_at": now.isoformat(),
        "alerts": alerts,
        "seasonal": seasonal,
        "counts": {
            "high": sum(1 for a in alerts if a["severity"] == "high"),
            "total": len(alerts),
        },
    }

