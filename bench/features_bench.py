"""
features_bench.py — latency of the new user-facing features' compute paths + the value of the HTTP cache.

In-process, median of --runs runs (each run = --iters calls). External calls (Open-Meteo, data.gov.in) are
measured twice: cold (cache bypassed, real network, free APIs) and warm (file cache hit).

    python bench/features_bench.py --runs 3 --iters 200 [--no-network]
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ["GEMINI_ENABLED"] = "false"
os.environ.setdefault("AGRIVISION_HTTP_CACHE", tempfile.mkdtemp(prefix="agv_http_"))

from src.farm_cycle import http, market, planner, schemes, weather
from src.saathi import agentic_rag, intents, knowledge_index

OUT = ROOT / "bench" / "results"


def timeit(fn, iters: int) -> float:
    t0 = time.perf_counter()
    for _ in range(iters):
        fn()
    return (time.perf_counter() - t0) / iters * 1000


def med(fn, runs, iters):
    vals = [timeit(fn, iters) for _ in range(runs)]
    return round(statistics.median(vals), 4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--iters", type=int, default=200)
    ap.add_argument("--no-network", action="store_true")
    a = ap.parse_args()
    knowledge_index.search("warm up")
    cases = {
        "intent router (1 message)": lambda: intents.classify("gehu ke patte peele pad rahe hai kya karu"),
        "BM25 search over 89 docs": lambda: knowledge_index.search("how to save irrigation water"),
        "agentic RAG — answered first try": lambda: agentic_rag.run("drip irrigation water saving", allow_web=False),
        "agentic RAG — Hinglish, 1 rewrite": lambda: agentic_rag.run("gehu ke patte pe pile dhabbe", allow_web=False, allow_llm_rewrite=False),
        "agentic RAG — abstain (3 retrievals)": lambda: agentic_rag.run("best smartphone under 10000", allow_web=False, allow_llm_rewrite=False),
        "crop planner (15 crops)": lambda: planner.recommend("Punjab", "rabi", "assured", 2),
        "scheme matcher (10 schemes)": lambda: schemes.match({"owns_land": True, "land_acres": 2, "age": 30, "grows_crops": True}),
    }
    res = {name: {"ms_per_call": med(fn, a.runs, a.iters)} for name, fn in cases.items()}
    net = {}
    if not a.no_network:
        def cold_weather():
            for p in Path(http.CACHE_DIR).glob("*.json"):
                p.unlink()
            return weather.forecast("Ludhiana")
        cold = [timeit(cold_weather, 1) for _ in range(a.runs)]
        warm = med(lambda: weather.forecast("Ludhiana"), a.runs, 50)
        net["weather.forecast (geocode + forecast)"] = {"cold_ms_median": round(statistics.median(cold), 1), "warm_cache_ms": warm}
        os.environ.pop("DATA_GOV_IN_API_KEY", None)
        market.best_markets("potato", "Uttar Pradesh", "Agra")  # fills geocode cache
        warm_m = med(lambda: market.best_markets("potato", "Uttar Pradesh", "Agra"), a.runs, 20)

        def cold_market():
            for p in Path(http.CACHE_DIR).glob("*.json"):
                p.unlink()
            return market.best_markets("potato", "Uttar Pradesh", "Agra")
        cold_m = [timeit(cold_market, 1) for _ in range(a.runs)]
        net["market.best_markets (snapshot prices + ~11 geocodes)"] = {"cold_ms_median": round(statistics.median(cold_m), 1), "warm_cache_ms": warm_m}
    report = {"compute": res, "network": net, "runs": a.runs, "iters": a.iters}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "features_bench.json").write_text(json.dumps(report, indent=1))
    lines = ["# New feature paths — latency (in-process, median of runs)", "", "| path | ms / call |", "|---|---|"]
    lines += [f"| {k} | {v['ms_per_call']} |" for k, v in res.items()]
    if net:
        lines += ["", "External free APIs — cold (network) vs warm (file cache):", "", "| call | cold ms | warm ms | speed-up |", "|---|---|---|---|"]
        lines += [f"| {k} | {v['cold_ms_median']} | {v['warm_cache_ms']} | {v['cold_ms_median'] / max(v['warm_cache_ms'], 1e-3):.0f}× |" for k, v in net.items()]
    (OUT / "features_bench.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
