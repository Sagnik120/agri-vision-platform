"""
demo.py — one-tap demo accounts (judges, reviewers, interviewers) with a realistic, lived-in farm.

Enabled by AGRIVISION_DEMO_LOGIN (default on for local runs; the production guard refuses to start with it on).
Seeding is idempotent: the first demo login creates the farmer and their data, later logins reuse it.
Demo farmers are fictional; phone numbers use the unallocated 90000 0000x range.
"""

from __future__ import annotations

import json
import os
from datetime import date, timedelta

from src.api import repository
from src.zone3_memory.db import auth, engine

DEMO_PIN = "1234"

PERSONAS: dict[str, dict] = {
    "ramesh": {
        "phone": "9000000001", "name": "Ramesh Kumar", "region": "Uttar Pradesh",
        "summary": "Wheat, potato and mustard on 3 acres near Agra · 2 cows, 1 buffalo · English",
        "details": {"district": "Agra", "acres": 3.0, "irrigation": "limited", "crops": ["wheat", "potato", "mustard"],
                    "animals": {"cattle": 2, "buffalo": 1}, "owns_land": True, "category": "obc", "is_woman": False,
                    "language": "en"},
        "plans": [("wheat", 44, 2.0), ("potato", 60, 1.0)],
        "animals": [("cattle", "Gauri", {"fmd_vaccine": 170, "deworming": 30}), ("cattle", "Lakshmi", {"fmd_vaccine": 200}),
                    ("buffalo", "Kali", {})],
        "checks": [
            (21, "crop", "Potato___Early_blight", 0.91, "local", "Potato Early blight", "probable",
             "Early blight (Alternaria) on potato leaves: brown spots with rings, older leaves first.",
             ["Remove badly spotted lower leaves", "Avoid overhead irrigation in the evening",
              "Use a recommended fungicide as per the label / KVK advice"], ""),
            (9, "crop", "Wheat___Healthy", 0.88, "local", "Wheat Healthy", "probable",
             "The wheat leaf looks healthy. Keep scouting weekly for yellow rust stripes.", ["Scout weekly", "Keep field weed-free"], ""),
        ],
    },
    "sunita": {
        "phone": "9000000002", "name": "Sunita Devi", "region": "Maharashtra",
        "summary": "Onion, tomato and soybean on 2 acres in Nashik · 4 goats, 1 cow · Hindi",
        "details": {"district": "Nashik", "acres": 2.0, "irrigation": "assured", "crops": ["onion", "tomato", "soybean"],
                    "animals": {"goat": 4, "cattle": 1}, "owns_land": True, "category": "general", "is_woman": True,
                    "language": "hi"},
        "plans": [("onion", 35, 1.5)],
        "animals": [("goat", "Chhoti", {"ppr_vaccine": 400}), ("goat", "Bholi", {}), ("cattle", "Ganga", {"lsd_vaccine": 330})],
        "checks": [
            (12, "crop", "Tomato___Late_blight", 0.84, "cloud", "Tomato Late blight", "probable",
             "Late blight on tomato: dark, water-soaked patches that spread fast in cool, humid weather.",
             ["Remove and destroy infected leaves", "Improve air flow; avoid wetting leaves",
              "Ask KVK for a recommended fungicide; follow the label"], "Spreads fast in humid weather — act within 2 days."),
        ],
    },
}


def enabled() -> bool:
    return os.environ.get("AGRIVISION_DEMO_LOGIN", "true").strip().lower() in ("1", "true", "yes", "on")


def personas() -> list[dict]:
    return [{"id": k, "name": p["name"], "region": p["region"], "district": p["details"]["district"],
             "summary": p["summary"], "language": p["details"]["language"]} for k, p in PERSONAS.items()]


def ensure(persona_id: str) -> str:
    """Create the demo farmer (and their farm data) if needed; return farm_id."""
    p = PERSONAS[persona_id]
    farm_id = auth.login(p["phone"], DEMO_PIN)
    if farm_id:
        return farm_id
    farm_id = auth.signup(p["phone"], DEMO_PIN, p["name"])
    today = date.today()
    with engine.connect() as conn:
        conn.execute("UPDATE farm SET location = ? WHERE farm_id = ?", (p["region"], farm_id))
    repository.update_farm_details(farm_id, p["details"])

    from src.farm_cycle import livestock, tracker
    for crop, days_ago, acres in p["plans"]:
        tracker.create_plan(farm_id, crop, (today - timedelta(days=days_ago)).isoformat(), acres)
    for species, tag, events in p["animals"]:
        aid = livestock.add_animal(farm_id, species, tag)
        for key, days_ago in events.items():
            livestock.record_event(farm_id, aid, key, (today - timedelta(days=days_ago)).isoformat())

    with engine.connect() as conn:
        for days_ago, domain, pred, conf, route, cond, certainty, summary, actions, warning in p["checks"]:
            ts = f"{(today - timedelta(days=days_ago)).isoformat()} 09:30:00"
            obs = engine.insert_id(conn, "INSERT INTO observations (farm_id, domain, image_prediction, visual_confidence, "
                                         "farmer_text, sensor_json, route, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                                   (farm_id, domain, pred, conf, "", "{}", route, ts), "observation_id")
            dx = engine.insert_id(conn, "INSERT INTO diagnoses (observation_id, condition, certainty, final_confidence, created_at) "
                                        "VALUES (?, ?, ?, ?, ?)", (obs, cond, certainty, conf, ts), "diagnosis_id")
            engine.insert_id(conn, "INSERT INTO advisories (diagnosis_id, source, summary, actions_json, warning, created_at) "
                                   "VALUES (?, ?, ?, ?, ?, ?)",
                             (dx, "local_offline" if route == "local" else "cloud_gemini", summary, json.dumps(actions), warning, ts),
                             "advisory_id")
    return farm_id
