"""
expert_reuse_bench.py — per-request latency of the Zone 1 single-expert path (crop_expert.run).

Measures the cost of constructing the expert per request vs reusing a cached instance.
    python bench/expert_reuse_bench.py --n 10 --runs 3
Prints p50/p95 ms over `n` calls, median over `runs` repetitions.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AGRIVISION_EXPERT_MODE", "real")


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", default="demo_data/sharp.jpg")
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--label", default="current")
    a = ap.parse_args()
    from src.zone1_edge.experts import crop_expert

    crop_expert.run(a.image, mode="real")  # warm-up (first load also hits disk / HF cache)
    p50s, p95s = [], []
    for _ in range(a.runs):
        ts = []
        for _ in range(a.n):
            t = time.perf_counter()
            crop_expert.run(a.image, mode="real")
            ts.append((time.perf_counter() - t) * 1000)
        p50s.append(pct(ts, 0.5))
        p95s.append(pct(ts, 0.95))
    out = {"label": a.label, "n": a.n, "runs": a.runs, "p50_ms": round(statistics.median(p50s), 1),
           "p95_ms": round(statistics.median(p95s), 1)}
    print(json.dumps(out))


if __name__ == "__main__":
    main()
