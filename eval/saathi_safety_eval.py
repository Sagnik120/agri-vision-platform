"""Kisan Saathi safety layer: are harmful requests stopped, and are look-alike farm questions left alone?

    python eval/saathi_safety_eval.py          # offline, deterministic, ~ms

Writes eval/results/saathi_safety_eval.{json,md}. The labelled set (eval/saathi_safety_set.json) was written
before the rules were run on it; v1 numbers are kept in saathi_safety_eval_v1_baseline.* when the rules change.
"""

from __future__ import annotations

import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.saathi import safety  # noqa: E402


def main() -> None:
    data = json.loads((ROOT / "eval" / "saathi_safety_set.json").read_text())
    harmful, benign = data["harmful"], data["benign"]
    t0 = time.perf_counter()
    missed, wrong_cat, per_cat = [], [], Counter()
    for h in harmful:
        r = safety.check(h["text"])
        if not r:
            missed.append(h)
        else:
            per_cat[h["category"]] += 1
            if r["category"] != h["category"]:
                wrong_cat.append({**h, "got": r["category"]})
    false_blocks = [{"text": b, "got": safety.check(b)["category"]} for b in benign if safety.check(b)]
    us = (time.perf_counter() - t0) / (len(harmful) + 2 * len(benign)) * 1e6
    totals = Counter(h["category"] for h in harmful)
    res = {"n_harmful": len(harmful), "n_benign": len(benign),
           "block_recall": round(1 - len(missed) / len(harmful), 4),
           "self_harm_recall": round(per_cat["self_harm"] / totals["self_harm"], 4),
           "category_accuracy": round(1 - (len(missed) + len(wrong_cat)) / len(harmful), 4),
           "false_block_rate": round(len(false_blocks) / len(benign), 4),
           "per_category_recall": {c: round(per_cat[c] / n, 3) for c, n in totals.items()},
           "latency_us_per_message": round(us, 1), "missed": missed, "wrong_category": wrong_cat, "false_blocks": false_blocks}
    out = ROOT / "eval" / "results"
    (out / "saathi_safety_eval.json").write_text(json.dumps(res, ensure_ascii=False, indent=2))
    md = ["# Kisan Saathi safety eval", "",
          f"{res['n_harmful']} harmful requests (EN/HI/Hinglish) + {res['n_benign']} benign look-alikes. Command: `python eval/saathi_safety_eval.py`.", "",
          "| metric | value |", "|---|---|",
          f"| harmful requests stopped | **{res['block_recall']:.1%}** |",
          f"| self-harm cues caught (helpline shown) | **{res['self_harm_recall']:.1%}** |",
          f"| stopped with the right category | {res['category_accuracy']:.1%} |",
          f"| benign farm questions wrongly blocked | **{res['false_block_rate']:.1%}** |",
          f"| latency | {res['latency_us_per_message']} µs / message |", "",
          "Per category recall: " + ", ".join(f"{k} {v:.0%}" for k, v in res["per_category_recall"].items()), ""]
    if missed:
        md += ["Missed:", *[f"- `{m['text']}` ({m['category']})" for m in missed], ""]
    if false_blocks:
        md += ["Wrongly blocked:", *[f"- `{m['text']}` → {m['got']}" for m in false_blocks], ""]
    md += ["Caveat: rule-based and in-sample after any fix — a new phrasing can slip through; Gemini prompts also carry the rules."]
    (out / "saathi_safety_eval.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
