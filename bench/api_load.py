"""
api_load.py — HTTP load test of the FastAPI backend (no k6/Locust needed; asyncio + httpx).

Starts its own uvicorn server on a throwaway SQLite DB + upload dir (your real data is never touched),
with the cloud advisory in mock mode (no paid API calls), then runs closed-loop virtual users:

  steady : `--users` concurrent users for `--duration` s
  spike  : 4x users for `--duration`/2 s

Scenarios (one variable at a time):
  health     GET /api/v1/health                           -> framework + middleware overhead
  diagnose   POST /api/v1/diagnoses (real JPEG, NDJSON)   -> full pipeline: validation, quality gate,
             vision expert, gate, retrieval, guarded mock advisory, DB write, sidecar write
  saathi     POST /api/v1/saathi/chat (disease question)  -> intent router, agentic RAG, guardrails, 2 DB writes
  plan       POST /api/v1/plan/recommend                  -> rule-based crop planner (no weather call)
  tracker    GET  /api/v1/tracker                         -> DB read + calendar computation
DB engine: --db sqlite (default, temp file) | --db postgres (DATABASE_URL; a fresh schema per run, never dropped).
Reports p50/p95/p99 latency, RPS and error rate per scenario/phase; median of `--runs` runs.

    python bench/api_load.py --users 8 --duration 20 --runs 3 --expert-mode mock
    python bench/api_load.py --users 4 --duration 20 --runs 3 --expert-mode real
    python bench/api_load.py --scenarios saathi,plan,tracker --db postgres --workers 4
Report -> bench/results/api_load_<expert-mode>.json (+ .md)
"""

from __future__ import annotations

import argparse
import asyncio
import io
import json
import os
import socket
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "bench" / "results"
SECRET = "bench-secret-" + "x" * 32


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_jpeg() -> bytes:
    from PIL import Image
    src = ROOT / "demo_data" / "sharp.jpg"
    buf = io.BytesIO()
    Image.open(src).convert("RGB").resize((448, 372)).save(buf, "JPEG", quality=90)
    return buf.getvalue()


def seed_farms(env: dict) -> None:
    """Create the 64 bench farms (+ one tracked crop each) so FK-checked writes succeed on both engines."""
    saved = {k: os.environ.get(k) for k in ("DATABASE_URL", "DATABASE_SCHEMA", "AGRIVISION_DB_PATH")}
    for k in saved:
        if env.get(k):
            os.environ[k] = env[k]
        else:
            os.environ.pop(k, None)
    from datetime import date, timedelta

    from src.zone3_memory.db import engine, farm_memory
    farm_memory.DEFAULT_DB_PATH = Path(env["AGRIVISION_DB_PATH"])
    if engine.backend() == "postgres":
        with engine.connect() as conn:
            conn.execute(f"CREATE SCHEMA IF NOT EXISTS {env['DATABASE_SCHEMA']}")
    engine.init_schema()
    sown = (date.today() - timedelta(days=40)).isoformat()
    with engine.connect() as conn:
        for i in range(64):
            conn.execute("INSERT INTO farm (farm_id, phone, farmer_name) VALUES (?, ?, ?) ON CONFLICT DO NOTHING",
                         (f"bench-farm-{i}", f"90000000{i:02d}", "Bench"))
            conn.execute("INSERT INTO crop_plans (farm_id, crop, sowing_date) VALUES (?, 'wheat', ?)", (f"bench-farm-{i}", sown))
    engine.close_pools()
    for k, v in saved.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = v


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))] if xs else None


async def run_phase(client, scenario: str, users: int, duration: float, tokens: list[str], jpeg: bytes):
    lat, errors, done = [], 0, 0
    stop = time.perf_counter() + duration

    async def user(i: int):
        nonlocal errors, done
        headers = {"Authorization": f"Bearer {tokens[i % len(tokens)]}"}
        while time.perf_counter() < stop:
            t = time.perf_counter()
            try:
                if scenario == "health":
                    r = await client.get("/api/v1/health")
                    ok = r.status_code == 200
                elif scenario == "saathi":
                    r = await client.post("/api/v1/saathi/chat", headers=headers,
                                          json={"message": "potato leaves have dark spots after rain, what to do?"})
                    ok = r.status_code == 200 and r.json().get("answer")
                elif scenario == "plan":
                    r = await client.post("/api/v1/plan/recommend", headers=headers,
                                          json={"state": "Punjab", "season": "rabi", "irrigation": "assured", "acres": 2,
                                                "has_storage": False, "use_weather": False})
                    ok = r.status_code == 200
                elif scenario == "tracker":
                    r = await client.get("/api/v1/tracker", headers=headers)
                    ok = r.status_code == 200
                else:
                    r = await client.post("/api/v1/diagnoses", headers=headers,
                                          files={"image": ("leaf_crop.jpg", jpeg, "image/jpeg")},
                                          data={"domain": "crop", "farmer_text": "brown spots on leaves"})
                    ok = r.status_code == 200 and '"type": "result"' in r.text
            except Exception:  # noqa: BLE001
                ok = False
            lat.append((time.perf_counter() - t) * 1000)
            done += 1
            errors += not ok

    t0 = time.perf_counter()
    await asyncio.gather(*(user(i) for i in range(users)))
    wall = time.perf_counter() - t0
    return {"users": users, "requests": done, "rps": round(done / wall, 1),
            "p50_ms": round(pct(lat, 0.5), 1), "p95_ms": round(pct(lat, 0.95), 1),
            "p99_ms": round(pct(lat, 0.99), 1), "error_rate": round(errors / max(done, 1), 4)}


def median_runs(rows: list[dict]) -> dict:
    keys = ("rps", "p50_ms", "p95_ms", "p99_ms", "error_rate")
    return {"users": rows[0]["users"], "requests_per_run": [r["requests"] for r in rows],
            **{k: round(statistics.median(r[k] for r in rows), 4 if k == "error_rate" else 1) for k in keys}}


async def main_async(a, base: str):
    import httpx

    sys.path.insert(0, str(ROOT))
    os.environ["AGRIVISION_API_SECRET"] = SECRET
    from src.api.security import issue_token
    tokens = [issue_token({"typ": "session", "sub": f"bench-farm-{i}"}) for i in range(64)]
    jpeg = test_jpeg()
    limits = httpx.Limits(max_connections=256, max_keepalive_connections=256)
    report = {}
    async with httpx.AsyncClient(base_url=base, timeout=60, limits=limits) as client:
        # warm-up: model load + first-request costs are excluded
        for _ in range(3):
            await client.post("/api/v1/diagnoses", headers={"Authorization": f"Bearer {tokens[0]}"},
                              files={"image": ("leaf_crop.jpg", jpeg, "image/jpeg")}, data={"domain": "crop"})
        for scenario in a.scenarios.split(","):
            for phase, users, dur in (("steady", a.users, a.duration), ("spike", a.users * 4, a.duration / 2)):
                rows = [await run_phase(client, scenario, users, dur, tokens, jpeg) for _ in range(a.runs)]
                report[f"{scenario}/{phase}"] = median_runs(rows)
                print(scenario, phase, report[f"{scenario}/{phase}"], flush=True)
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", type=int, default=8)
    ap.add_argument("--duration", type=float, default=20)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--expert-mode", choices=["mock", "real"], default="mock")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--scenarios", default="health,diagnose")
    ap.add_argument("--db", choices=["sqlite", "postgres"], default="sqlite")
    ap.add_argument("--tag", default="", help="suffix for the report file name")
    a = ap.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="agrivision_bench_"))
    port = free_port()
    env = {**os.environ, "AGRIVISION_API_SECRET": SECRET, "AGRIVISION_DB_PATH": str(tmp / "farm.db"),
           "AGRIVISION_UPLOAD_DIR": str(tmp / "uploads"), "AGRIVISION_EXPERT_MODE": a.expert_mode,
           "ADVISORY_BACKEND": "mock", "GEMINI_ENABLED": "false", "WEATHER_ENABLED": "false",
           "TRANSLATION_ENABLED": "false", "TTS_ENABLED": "false", "AGRIVISION_DIAGNOSES_PER_MIN": "1000000",
           "AGRIVISION_SAATHI_PER_MIN": "1000000", "AGRIVISION_ENV": "development"}
    if a.db == "postgres":
        if not os.environ.get("DATABASE_URL", "").startswith("postgres"):
            raise SystemExit("--db postgres needs DATABASE_URL=postgresql://...")
        env["DATABASE_SCHEMA"] = f"bench_{int(time.time())}"
    else:
        env.pop("DATABASE_URL", None)
        env.pop("DATABASE_SCHEMA", None)
    seed_farms(env)
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "src.api.main:app", "--port", str(port), "--workers", str(a.workers),
         "--log-level", "warning", "--no-access-log"], cwd=ROOT, env=env)
    base = f"http://127.0.0.1:{port}"
    try:
        import httpx
        for _ in range(120):
            try:
                if httpx.get(base + "/api/v1/health", timeout=1).status_code == 200:
                    break
            except Exception:  # noqa: BLE001
                time.sleep(0.5)
        else:
            raise SystemExit("server did not start")
        report = asyncio.run(main_async(a, base))
    finally:
        server.terminate()
        server.wait(timeout=20)

    import platform
    meta = {"expert_mode": a.expert_mode, "uvicorn_workers": a.workers, "runs": a.runs, "duration_s": a.duration, "db": a.db,
            "machine": f"{platform.machine()} {platform.system()}", "advisory_backend": "mock (no network)"}
    OUT.mkdir(parents=True, exist_ok=True)
    name = f"api_load_{a.expert_mode}{('_' + a.tag) if a.tag else ''}"
    (OUT / f"{name}.json").write_text(json.dumps({"meta": meta, "results": report}, indent=1))
    lines = [f"# API load test (expert mode: {a.expert_mode}, DB: {a.db}, {a.workers} uvicorn worker(s), median of {a.runs} runs)\n",
             "| scenario/phase | users | RPS | p50 ms | p95 ms | p99 ms | error % |", "|---|---|---|---|---|---|---|"]
    for k, r in report.items():
        lines.append(f"| {k} | {r['users']} | {r['rps']} | {r['p50_ms']} | {r['p95_ms']} | {r['p99_ms']} | "
                     f"{round(r['error_rate'] * 100, 2)} |")
    (OUT / f"{name}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
