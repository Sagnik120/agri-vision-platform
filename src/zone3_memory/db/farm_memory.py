"""
farm_memory.py — Private Farm Memory (Zone 3).

Every analysis run writes observation -> diagnosis -> advisory, and the
recent history is fed back to the advisor as contract #6 `farm_history`
(with citable `H<id>` refs). Storage is SQLite by default or PostgreSQL when
DATABASE_URL is set — see engine.py; the SQL here is engine-neutral.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from src.zone3_memory.db import engine

SCHEMA_PATH = engine.SQLITE_SCHEMA
# AGRIVISION_DB_PATH lets Docker / load tests point at a volume or a throwaway SQLite file.
DEFAULT_DB_PATH = Path(os.environ.get("AGRIVISION_DB_PATH") or
                       Path(__file__).resolve().parents[3] / "var" / "farm_memory.db")


def init_db(db_path: str = None) -> None:
    """Create tables on the configured engine (SQLite file, or Postgres when DATABASE_URL is set)."""
    global DEFAULT_DB_PATH
    if db_path:
        DEFAULT_DB_PATH = Path(db_path)
    engine.init_schema()


def save_observation(farm_id: str, domain: str, image_prediction: str,
                      visual_confidence: float, farmer_text: str,
                      sensor_json: str, route: str, animal_id: str = None) -> int:
    with engine.connect() as conn:
        return engine.insert_id(conn, """
            INSERT INTO observations
            (farm_id, animal_id, domain, image_prediction, visual_confidence, farmer_text, sensor_json, route)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (farm_id, animal_id, domain, image_prediction, visual_confidence, farmer_text, sensor_json, route),
            "observation_id")


def save_diagnosis(observation_id: int, condition: str, certainty: str,
                    final_confidence: float) -> int:
    with engine.connect() as conn:
        return engine.insert_id(conn, """
            INSERT INTO diagnoses (observation_id, condition, certainty, final_confidence)
            VALUES (?, ?, ?, ?)
        """, (observation_id, condition, certainty, final_confidence), "diagnosis_id")


def save_advisory(diagnosis_id: int, source: str, summary: str,
                   actions: list, warning: str) -> int:
    actions_json = json.dumps(actions) if actions else None
    with engine.connect() as conn:
        return engine.insert_id(conn, """
            INSERT INTO advisories (diagnosis_id, source, summary, actions_json, warning)
            VALUES (?, ?, ?, ?, ?)
        """, (diagnosis_id, source, summary, actions_json, warning), "advisory_id")


def get_farm_history(farm_id: str, limit: int = 5) -> str:
    from datetime import datetime, timezone
    with engine.connect() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT o.created_at, d.condition, d.certainty, a.summary
            FROM observations o
            JOIN diagnoses d ON o.observation_id = d.observation_id
            LEFT JOIN advisories a ON d.diagnosis_id = a.diagnosis_id
            WHERE o.farm_id = ?
            ORDER BY o.created_at DESC
            LIMIT ?
        ''', (farm_id, limit))
        rows = cursor.fetchall()
        
        if not rows:
            return "No prior history for this farm."
            
        history = []
        for row in rows:
            created_at, condition, certainty, summary = row
            try:
                dt = datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S')
                days_ago = (datetime.now(timezone.utc).replace(tzinfo=None) - dt).days
                time_str = f"{days_ago} days ago" if days_ago > 0 else "Today"
            except ValueError:
                time_str = created_at
            
            entry = f"{time_str}: {condition} ({certainty})"
            if summary:
                entry += f", advised: {summary}"
            history.append(entry)
            
        return "\\n".join(history)


def get_farm_history_records(farm_id: str, limit: int = 5) -> list[dict]:
    """
    Recent history rows, each with a stable citation reference `H<observation_id>`
    so cloud advisories can state exactly which past observations they used
    (and the validator can check those references were really provided).
    """
    with engine.connect() as conn:
        rows = conn.execute('''
            SELECT o.observation_id, o.created_at, o.domain, d.condition, d.certainty, a.summary
            FROM observations o
            JOIN diagnoses d ON o.observation_id = d.observation_id
            LEFT JOIN advisories a ON d.diagnosis_id = a.diagnosis_id
            WHERE o.farm_id = ?
            ORDER BY o.created_at DESC, o.observation_id DESC
            LIMIT ?
        ''', (farm_id, limit)).fetchall()
    return [{**dict(r), "ref": f"H{r['observation_id']}"} for r in rows]


def format_farm_history(records: list[dict]) -> str:
    """Contract #6 `farm_history` string, one `[H<id>] ...` line per record."""
    if not records:
        return "No prior history for this farm."
    lines = []
    for r in records:
        line = f"[{r['ref']}] {r['created_at']}: {r['condition']} ({r['certainty']})"
        if r.get("summary"):
            line += f", advised: {r['summary']}"
        lines.append(line)
    return "\n".join(lines)


def update_farm_location(farm_id: str, location: str) -> None:
    """Persist the farm's region (used as advisory context)."""
    with engine.connect() as conn:
        conn.execute("UPDATE farm SET location = ? WHERE farm_id = ?", (location, farm_id))


def get_farm_location(farm_id: str) -> str | None:
    with engine.connect() as conn:
        row = conn.execute("SELECT location FROM farm WHERE farm_id = ?", (farm_id,)).fetchone()
    return row[0] if row else None


def get_all_history_records(farm_id: str) -> list[dict]:
    with engine.connect() as conn:
        cursor = conn.cursor()
        cursor.execute('''
            SELECT o.created_at, o.domain, d.condition, d.certainty, a.summary, a.source
            FROM observations o
            JOIN diagnoses d ON o.observation_id = d.observation_id
            LEFT JOIN advisories a ON d.diagnosis_id = a.diagnosis_id
            WHERE o.farm_id = ?
            ORDER BY o.created_at DESC
        ''', (farm_id,))
        return [dict(row) for row in cursor.fetchall()]


if __name__ == "__main__":
    init_db()
    print(f"DB initialized at {DEFAULT_DB_PATH}")
