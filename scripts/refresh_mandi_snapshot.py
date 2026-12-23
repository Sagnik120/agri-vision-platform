"""Refresh src/farm_cycle/data/mandi_snapshot.json (offline fallback) from data.gov.in.

Uses DATA_GOV_IN_API_KEY if set, else data.gov.in's public demo key (10 records per call).
Free government API — no billing. Run: .venv/bin/python scripts/refresh_mandi_snapshot.py
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.farm_cycle.http import USER_AGENT
from src.farm_cycle.market import COMMODITY, RESOURCE_URL, SNAPSHOT

DEMO_KEY = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"  # published on data.gov.in API docs
PAIRS = [("wheat", "Uttar Pradesh"), ("wheat", "Madhya Pradesh"), ("wheat", "Punjab"), ("paddy", "Punjab"),
         ("paddy", "Uttar Pradesh"), ("potato", "Punjab"), ("potato", "Uttar Pradesh"), ("onion", "Maharashtra"),
         ("onion", "Madhya Pradesh"), ("tomato", "Karnataka"), ("tomato", "Maharashtra"), ("soybean", "Madhya Pradesh"),
         ("soybean", "Maharashtra"), ("mustard", "Rajasthan"), ("cotton", "Gujarat"), ("maize", "Karnataka"),
         ("gram", "Madhya Pradesh"), ("groundnut", "Gujarat"), ("bajra", "Rajasthan"), ("tur", "Maharashtra")]

key = os.environ.get("DATA_GOV_IN_API_KEY") or DEMO_KEY
records = []
for crop, state in PAIRS:
    q = urllib.parse.urlencode({"api-key": key, "format": "json", "limit": 50,
                                "filters[commodity]": COMMODITY[crop], "filters[state.keyword]": state})
    try:
        req = urllib.request.Request(f"{RESOURCE_URL}?{q}", headers={"User-Agent": USER_AGENT})  # default Python UA is blocked
        with urllib.request.urlopen(req, timeout=20) as r:
            got = json.loads(r.read())["records"]
    except Exception as e:  # noqa: BLE001
        print(f"{crop}/{state}: {type(e).__name__}")
        continue
    print(f"{crop}/{state}: {len(got)}")
    records += got
    time.sleep(0.5)
if not records:
    sys.exit("no records fetched — keeping the existing snapshot")
SNAPSHOT.write_text(json.dumps({"fetched": date.today().isoformat(), "source": "data.gov.in Agmarknet daily prices",
                                "records": records}, ensure_ascii=False, indent=0))
print(f"wrote {len(records)} records -> {SNAPSHOT}")
