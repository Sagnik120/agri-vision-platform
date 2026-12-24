"""Write eval/results/metrics_summary.{json,md}: every headline number with its baseline, source and command.

    python eval/summarize_metrics.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.api.metrics_summary import build  # noqa: E402


def main() -> None:
    s = build()
    out = ROOT / "eval" / "results"
    (out / "metrics_summary.json").write_text(json.dumps(s, ensure_ascii=False, indent=2))
    lines = ["# Metrics summary", "", f"Generated {s['generated_at']} from eval/results and bench/results.", ""]
    for g in s["groups"]:
        lines += [f"## {g}", "", "| metric | before | now | source |", "|---|---|---|---|"]
        for m in (m for m in s["metrics"] if m["group"] == g):
            unit = "" if m["unit"] == "%" else f" {m['unit']}"
            pct = "%" if m["unit"] == "%" else ""
            before = f"{m['baseline']}{pct}{unit}" if m["baseline"] is not None else "—"
            lines.append(f"| {m['label']} | {before} | **{m['value']}{pct}{unit}** | `{m['command']}` |")
        lines.append("")
    (out / "metrics_summary.md").write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
