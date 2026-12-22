"""
uncertainty.py — Zone 1 uncertainty: OOD suspicion + split-conformal prediction sets.

Why this exists
---------------
The measured MoE calibration (docs/system/evaluation_results.md) shows the classic failure of softmax
confidence: an image routed to the wrong expert is forced into that expert's label set and the expert is
often *confidently* wrong. A single confidence threshold cannot express "it is one of these two diseases".
Two cheap, model-agnostic tools fix the farmer-facing behaviour without retraining:

1. OOD suspicion (no labels needed): low top-1 probability, a small top-1/top-2 margin, or a near-uniform
   distribution (high normalised entropy) mean the image probably is not something the expert knows
   (non-crop photo, unseen disease, heavy occlusion). Those cases are never shown as a confident diagnosis;
   the farmer is asked to retake / consult, and the cloud tier (which sees the raw image) is asked instead.

2. Split-conformal prediction sets (LAC / "least ambiguous classifier", Sadinle et al. 2019):
   score s = 1 - p(true class) on a held-out calibration split; qhat = the ceil((n+1)(1-alpha))/n quantile.
   At inference the set {y : p(y) >= 1 - qhat} contains the true label with probability >= 1 - alpha
   (marginal guarantee under exchangeability). Set size is itself an uncertainty signal: size 1 = decisive,
   size >= 3 = ask a human. Calibration is per domain because crop and livestock experts have different
   score distributions (pooled calibration under-covers the minority domain).

   qhat values are loaded from MODEL_CACHE_DIR/conformal.json, produced by
   `python -m training.calibrate_conformal`. Without that file the set is a clearly-labelled *uncalibrated*
   fallback (smallest top-k reaching 90% mass), never presented as guaranteed.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache

from src.zone1_edge import config

# OOD thresholds. Chosen conservatively; eval/ood_eval.py reports their refusal / false-refusal rates.
OOD_MIN_TOP1 = 0.40          # below this the top label is basically a guess
OOD_MIN_MARGIN = 0.10        # top-1 vs top-2 too close to call ...
OOD_MAX_NORM_ENTROPY = 0.85  # ... AND the distribution is near uniform
DEFAULT_ALPHA = 0.10


def predictive_stats(top_k: list) -> dict:
    """top_k: [[label, prob], ...] sorted desc (contract #1). Works with a truncated top-k."""
    probs = [max(0.0, float(p)) for _, p in (top_k or [])]
    if not probs:
        return {"top1": 0.0, "margin": 0.0, "norm_entropy": 1.0, "n": 0}
    total = sum(probs) or 1.0
    q = [p / total for p in probs]
    ent = -sum(p * math.log(p) for p in q if p > 0)
    norm_ent = ent / math.log(len(q)) if len(q) > 1 else 0.0
    top1 = probs[0]
    margin = top1 - (probs[1] if len(probs) > 1 else 0.0)
    return {"top1": round(top1, 4), "margin": round(margin, 4), "norm_entropy": round(norm_ent, 4), "n": len(q)}


def ood_check(top_k: list) -> dict:
    s = predictive_stats(top_k)
    reasons = []
    if s["top1"] < OOD_MIN_TOP1:
        reasons.append(f"top-1 probability {s['top1']:.2f} < {OOD_MIN_TOP1}")
    if s["n"] > 1 and s["margin"] < OOD_MIN_MARGIN and s["norm_entropy"] > OOD_MAX_NORM_ENTROPY:
        reasons.append(f"ambiguous: margin {s['margin']:.2f}, entropy {s['norm_entropy']:.2f}")
    return {"ood_suspect": bool(reasons), "reasons": reasons, **s}


# ---------------------------------------------------------------------------
# Conformal
# ---------------------------------------------------------------------------


def calibrate_lac(true_class_probs: list[float], alpha: float = DEFAULT_ALPHA) -> float:
    """qhat for LAC sets from p(true class) on a calibration split (finite-sample corrected quantile)."""
    n = len(true_class_probs)
    if n == 0:
        raise ValueError("need at least one calibration example")
    scores = sorted(1.0 - float(p) for p in true_class_probs)
    rank = math.ceil((n + 1) * (1 - alpha))
    if rank > n:  # too few points for this alpha: the honest answer is "include everything"
        return 1.0
    return scores[rank - 1]


def lac_set(top_k: list, qhat: float) -> list[str]:
    thr = 1.0 - qhat
    out = [lbl for lbl, p in (top_k or []) if float(p) >= thr - 1e-12]
    return out or ([top_k[0][0]] if top_k else [])


@lru_cache(maxsize=1)
def _load_conformal() -> dict:
    path = config.MODEL_CACHE_DIR / "conformal.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def prediction_set(top_k: list, domain: str, mass: float = 0.90) -> dict:
    """Calibrated LAC set when qhat exists for the domain, else an explicitly uncalibrated cumulative-mass set."""
    entry = _load_conformal().get(domain)
    if entry and "qhat" in entry:
        labels = lac_set(top_k, float(entry["qhat"]))
        return {"labels": labels, "size": len(labels), "calibrated": True,
                "alpha": entry.get("alpha", DEFAULT_ALPHA), "coverage_target": 1 - entry.get("alpha", DEFAULT_ALPHA)}
    labels, cum = [], 0.0
    for lbl, p in top_k or []:
        labels.append(lbl)
        cum += float(p)
        if cum >= mass:
            break
    return {"labels": labels, "size": len(labels), "calibrated": False, "alpha": None, "coverage_target": None}


def assess(top_k: list, domain: str) -> dict:
    """One call for the pipeline: OOD flags + prediction set."""
    return {**ood_check(top_k), "prediction_set": prediction_set(top_k, domain)}
