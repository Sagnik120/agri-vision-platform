"""
coverage_gate.py — "Is this image something our expert was actually trained on?" (embedding-space OOD).

Problem (measured, eval/results/cv_eval.md): a classifier only knows its own label set. Shown a grape
leaf, a potato/maize model answers "potato early blight" with 0.8-0.99 softmax confidence, so no
confidence threshold can catch it. Softmax-based OOD scores reach only ~0.7 AUROC on such near-OOD
images.

Signals (any one failing -> not covered):
  1. calibrated max-softmax: top-1 prob below msp_tau, the 5th percentile of top-1 on held-out in-distribution
     training images. A *model-specific* threshold: a fine-tuned expert is ~0.99 sure on what it knows, so a
     generic 0.4/0.75 floor is far too lax (measured AUROC of max-softmax vs near-OOD: 0.956).
  2. kNN similarity in CLIP space below tau (strong on far-OOD, AUROC 1.0; weaker on near-OOD, 0.78,
     because leaves of different crops look alike to CLIP).
  3. zero-shot "plant vs not-a-plant".

kNN method: distance in a shared embedding space (Sun et al., ICML 2022, "Out-of-distribution detection
with deep nearest neighbors"). A small *support bank* of CLIP image embeddings is built from TRAINING
images of the classes the active expert supports (training/build_ood_bank.py). At inference:

    sim = mean cosine similarity to the k nearest bank embeddings
    covered = sim >= tau

tau is set on held-out *training* images (never the test set) at a target in-distribution acceptance
rate (default 95%). A zero-shot "plant vs not-a-plant" check catches food/people/objects as well.
Cost: one CLIP ViT-B/32 forward pass (~45 ms CPU) + a 1-NN dot product over a few hundred vectors.

If the bank file or CLIP is unavailable (mock mode, minimal install) the gate reports available=False
and the pipeline behaves exactly as before (fail-open is acceptable here because the confidence gate
and cloud escalation still apply; it is reported in the API response so it is never silent).
"""

from __future__ import annotations

import functools
import re

from src.zone1_edge import config

PLANT_PROMPTS = ("a photo of a plant leaf", "a close-up photo of a diseased crop leaf", "a photo of a green plant")
OTHER_PROMPTS = ("a photo of food on a plate", "a photo of an animal", "a photo of a person",
                 "a photo of an object", "a screenshot or document", "a photo of a room or building")

_PREFIX = {"corn_maize": "maize", "corn": "maize", "pepper_bell": "pepper", "cherry_including_sour": "cherry",
           "orange": "citrus"}


def species_of(raw_label: str) -> str:
    """'Corn_(maize)___Common_rust_' -> 'maize'; 'Apple___healthy' -> 'apple' (no healthy-merging)."""
    key = re.sub(r"[^a-z0-9]+", "_", (raw_label or "").lower()).strip("_")
    for src, dst in _PREFIX.items():
        if key.startswith(src + "_") or key == src:
            return dst
    return key.split("_")[0]


def bank_path(domain: str):
    return config.MODEL_CACHE_DIR / f"ood_bank_{domain}.npz"


@functools.lru_cache(maxsize=4)
def _load_bank(domain: str):
    import numpy as np

    p = bank_path(domain)
    if not p.exists():
        return None
    z = np.load(p, allow_pickle=False)
    return {"emb": z["emb"].astype("float32"), "labels": [str(x) for x in z["labels"]],
            "tau": float(z["tau"]), "k": int(z["k"]), "model": str(z["model"]),
            "msp_tau": float(z["msp_tau"]) if "msp_tau" in z.files else None,
            "species": sorted({species_of(lbl) for lbl in z["labels"]})}


def knn_similarity(query, bank_emb, k: int) -> tuple[float, int]:
    import numpy as np

    sims = bank_emb @ query
    k = max(1, min(k, len(sims)))
    top = np.argpartition(-sims, k - 1)[:k]
    return float(sims[top].mean()), int(top[np.argmax(sims[top])])


def check(image_path: str, domain: str = "crop", top1: float | None = None) -> dict:
    """top1: the expert's max softmax probability for this image (checked against the calibrated msp_tau)."""
    bank = _load_bank(domain)
    if bank is None:
        return {"available": False, "reason": f"no OOD bank at {bank_path(domain).name}"}
    try:
        from PIL import Image

        from src.zone1_edge.semantic import clip_zero_shot as clip
        emb = clip.image_embedding(Image.open(image_path))
    except Exception as e:  # noqa: BLE001
        return {"available": False, "reason": f"CLIP unavailable ({type(e).__name__})"}
    q = emb[0].detach().numpy().astype("float32")
    sim, idx = knn_similarity(q, bank["emb"], bank["k"])
    zs = clip.classify(emb, PLANT_PROMPTS + OTHER_PROMPTS)
    p_plant = sum(p for lbl, p in zs if lbl in PLANT_PROMPTS)
    plant_like = p_plant >= 0.5
    msp_ok = bank["msp_tau"] is None or top1 is None or top1 >= bank["msp_tau"]
    covered = bool(sim >= bank["tau"] and plant_like and msp_ok)
    reason = None
    if not plant_like:
        reason = "This does not look like a plant photo."
    elif not msp_ok:
        reason = "The offline model is much less sure than it is on plants it knows."
    elif not covered:
        reason = "This plant/disease looks unlike anything the offline model was trained on."
    return {"available": True, "covered": covered, "plant_like": plant_like, "p_plant": round(p_plant, 4),
            "knn_similarity": round(sim, 4), "tau": round(bank["tau"], 4), "msp_tau": bank["msp_tau"], "msp_ok": msp_ok, "nearest_class": bank["labels"][idx],
            "supported_species": bank["species"], "reason": reason}
