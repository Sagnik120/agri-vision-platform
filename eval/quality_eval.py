"""
quality_eval.py — does the capture-quality gate reject bad photos and accept good ones?

Clean images: PlantVillage eval set (data/eval/plantvillage). Each clean image is also corrupted
synthetically (blur, motion blur, under/over-exposure, low contrast, tiny resolution). Reported per
corruption: rejection rate (higher = better); for clean images: false rejection rate (lower = better).

Split discipline: images are split by index parity. `--split tune` scores the even half (used while
changing thresholds), `--split test` scores the odd half (reported). Default: test.

    python eval/quality_eval.py --split test
Report -> eval/results/quality_eval_<split>.json
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from src.zone1_edge.quality.quality_check import compute_quality  # noqa: E402

OUT = Path("eval/results")


def corruptions(img: np.ndarray) -> dict[str, np.ndarray]:
    k = np.zeros((15, 15), np.float32)
    k[7, :] = 1 / 15
    return {
        "gaussian_blur_s4": cv2.GaussianBlur(img, (0, 0), 4),
        "gaussian_blur_s8": cv2.GaussianBlur(img, (0, 0), 8),
        "motion_blur_15px": cv2.filter2D(img, -1, k),
        "underexposed_x0.12": np.clip(img.astype(np.float32) * 0.12, 0, 255).astype(np.uint8),
        "overexposed_+200": np.clip(img.astype(np.int16) + 200, 0, 255).astype(np.uint8),
        "low_contrast_x0.05": np.clip((img.astype(np.float32) - img.mean()) * 0.05 + img.mean(), 0, 255).astype(np.uint8),
        "tiny_40px": cv2.resize(img, (40, 40)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["tune", "test"], default="test")
    a = ap.parse_args()
    files = sorted(Path("data/eval/plantvillage").glob("*/*.jpg"))
    files = files[(0 if a.split == "tune" else 1)::2]
    if not files:
        raise SystemExit("No eval data. Run: python eval/fetch_eval_data.py")
    rej, flagged, n = Counter(), Counter(), Counter()
    false_rejects = []
    for f in files:
        img = cv2.imread(str(f))
        q = compute_quality(img)
        n["clean"] += 1
        flagged["clean"] += q["quality_flag"] != "ok"
        if q["quality_flag"] == "reject":
            rej["clean"] += 1
            false_rejects.append({"image": f"{f.parent.name}/{f.name}", "reasons": q["reasons"]})
        for name, bad in corruptions(img).items():
            n[name] += 1
            fl = compute_quality(bad)["quality_flag"]
            rej[name] += fl == "reject"
            flagged[name] += fl != "ok"
    rep = {"split": a.split, "n_clean": n["clean"],
           "false_reject_rate_clean": round(rej["clean"] / n["clean"], 4),
           "clean_warn_or_reject_rate": round(flagged["clean"] / n["clean"], 4),
           "reject_rate": {k: round(rej[k] / n[k], 4) for k in n if k != "clean"},
           "warn_or_reject_rate": {k: round(flagged[k] / n[k], 4) for k in n if k != "clean"},
           "false_reject_examples": false_rejects[:10]}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"quality_eval_{a.split}.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
