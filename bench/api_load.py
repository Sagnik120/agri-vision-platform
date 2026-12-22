"""
api_load.py — HTTP load test of the FastAPI backend (no k6/Locust needed; asyncio + httpx).

Starts its own uvicorn server on a throwaway SQLite DB + upload dir (your real data is never touched),
with the cloud advisory in mock mode (no paid API calls), then runs closed-loop virtual users:

  steady : `--users` concurrent users for `--duration` s
  spike  : 4x users for `--duration`/2 s

Scenarios (one variable at a time):
  health     GET /api/v1/health                           -> framework + middleware overhead
  diagnose   POST /api/v1/diagnoses (real JPEG, NDJSON)   -> full pipeline: validation, quality gate,
             vision expert, gate, retrieval, guarded mock advisory, SQLite write, sidecar write
Reports p50/p95/p99 latency, RPS and error rate per scenario/phase; median of `--runs` runs.

    python bench/api_load.py --users 8 --duration 20 --runs 3 --expert-mode mock
    python bench/api_load.py --users 4 --duration 20 --runs 3 --expert-mode real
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
        for scenario in ("health", "diagnose"):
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
    a = ap.parse_args()

    tmp = Path(tempfile.mkdtemp(prefix="agrivision_bench_"))
    port = free_port()
    env = {**os.environ, "AGRIVISION_API_SECRET": SECRET, "AGRIVISION_DB_PATH": str(tmp / "farm.db"),
           "AGRIVISION_UPLOAD_DIR": str(tmp / "uploads"), "AGRIVISION_EXPERT_MODE": a.expert_mode,
           "ADVISORY_BACKEND": "mock", "GEMINI_ENABLED": "false", "WEATHER_ENABLED": "false",
           "TRANSLATION_ENABLED": "false", "TTS_ENABLED": "false", "AGRIVISION_DIAGNOSES_PER_MIN": "1000000",
           "AGRIVISION_ENV": "development"}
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
    meta = {"expert_mode": a.expert_mode, "uvicorn_workers": a.workers, "runs": a.runs, "duration_s": a.duration,
            "machine": f"{platform.machine()} {platform.system()}", "advisory_backend": "mock (no network)"}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"api_load_{a.expert_mode}.json").write_text(json.dumps({"meta": meta, "results": report}, indent=1))
    lines = [f"# API load test (expert mode: {a.expert_mode}, {a.workers} uvicorn worker, median of {a.runs} runs)\n",
             "| scenario/phase | users | RPS | p50 ms | p95 ms | p99 ms | error % |", "|---|---|---|---|---|---|---|"]
    for k, r in report.items():
        lines.append(f"| {k} | {r['users']} | {r['rps']} | {r['p50_ms']} | {r['p95_ms']} | {r['p99_ms']} | "
                     f"{round(r['error_rate'] * 100, 2)} |")
    (OUT / f"api_load_{a.expert_mode}.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
