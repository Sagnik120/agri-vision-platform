"""
task_router.py — Person A, Zone 1 (Hour 3:45-4:15 of the plan).

Explicit UI-driven selection (Crop / Livestock buttons) — NOT a learned
classifier / MoE gate. Dispatches to the correct expert module based on a
passed-in domain string, and prints the "Detected task -> Expert selected"
line the demo script (Section 8) expects.
"""

from __future__ import annotations

import logging
import math

from src.zone1_edge.experts.crop_expert import run as _run_crop_single
from src.zone1_edge.experts.livestock_expert import run as _run_livestock_single


def _run_domain_expert(domain: str, image_path: str, mode: str = None) -> dict:
    """Intra-domain MoE (moe_gate -> 1 sub-expert) when enabled, else the single expert."""
    from src.zone1_edge.moe import moe_expert  # lazy: keeps router import light

    if moe_expert.moe_enabled(domain, mode):
        try:
            return moe_expert.run(domain, image_path, mode=mode)
        except Exception as e:  # noqa: BLE001 - never break the pipeline on MoE failure
            logger.warning("MoE path failed for %s (%s); using single expert.", domain, e)
    single = _run_crop_single if domain == "crop" else _run_livestock_single
    return single(image_path, mode=mode)


def run_crop_expert(image_path: str, mode: str = None) -> dict:
    return _run_domain_expert("crop", image_path, mode)


def run_livestock_expert(image_path: str, mode: str = None) -> dict:
    return _run_domain_expert("livestock", image_path, mode)

VALID_DOMAINS = ("crop", "livestock")
DOMAIN_PROMPTS = ("a photo of a plant leaf or crop", "a photo of a cow or livestock animal",
                  "a photo of something else entirely")
# Several phrasings per domain, summed: one "leaf" prompt lost to "cow" on a close-up of a rotting tomato fruit.
DOMAIN_GROUPS = {
    "crop": ("a photo of a plant leaf or crop", "a close-up photo of a diseased fruit or vegetable on the plant",
             "a photo of a crop growing in a field", "a photo of a plant stem, pod or grain with disease"),
    "livestock": ("a photo of a cow or livestock animal", "a photo of a buffalo, goat or sheep",
                  "a close-up photo of an animal's skin, mouth, hoof or udder"),
    "none": ("a photo of something else entirely", "a photo of food on a plate", "a photo of a person",
             "a screenshot or document"),
}


def _clip_domain(image_path: str) -> tuple[str, dict]:
    from PIL import Image

    from src.zone1_edge.semantic import clip_zero_shot as clip
    labels = tuple(lbl for g in DOMAIN_GROUPS.values() for lbl in g)
    res = dict(clip.classify(Image.open(image_path), labels))
    scores = {d: round(sum(float(res.get(lbl, 0.0)) for lbl in g), 3) for d, g in DOMAIN_GROUPS.items()}
    return max(scores, key=scores.get), scores
logger = logging.getLogger(__name__)

def compute_entropy(top_k: list) -> float:
    entropy = 0.0
    for item in top_k:
        p = float(item[1])
        if p > 0:
            entropy -= p * math.log(p)
    return entropy

def auto_route(image_path: str, mode: str = None) -> dict:
    from src.zone1_edge import config
    
    # 1. If in mock mode, use a simple filename heuristic to simulate semantic routing
    # This ensures exactly ONE expert is invoked per valid case.
    if mode == "mock" or config.EXPERT_MODE == "mock":
        img_name = image_path.lower()
        if any(w in img_name for w in ["crop", "tomato", "potato", "maize", "pepper", "plant", "leaf"]):
            chosen = "crop"
        elif any(w in img_name for w in ["livestock", "cow", "cattle", "animal", "health"]):
            chosen = "livestock"
        else:
            chosen = "none"
            
        if chosen == "none":
            return {"chosen_domain": "none", "expert_output": None}
        elif chosen == "crop":
            return {"chosen_domain": "crop", "expert_output": run_crop_expert(image_path, mode=mode)}
        else:
            return {"chosen_domain": "livestock", "expert_output": run_livestock_expert(image_path, mode=mode)}
        
    # 2. Real semantic routing with the shared, cached CLIP (was: a new pipeline per request, loaded from a
    #    local dir that is empty on a fresh clone -> silently fell back to the filename heuristic).
    try:
        top, _ = _clip_domain(image_path)
        if top == "crop":
            chosen, expert_res = "crop", run_crop_expert(image_path, mode=mode)
        elif top == "livestock":
            chosen, expert_res = "livestock", run_livestock_expert(image_path, mode=mode)
        else:
            chosen, expert_res = "none", None
    except Exception as e:  # noqa: BLE001
        logger.warning("Semantic router failed (%s), falling back to heuristic routing.", e)
        return auto_route(image_path, mode="mock")

    return {
        "chosen_domain": chosen,
        "expert_output": expert_res
    }

def route(domain: str, image_path: str, mode: str = None) -> dict:
    """
    domain: "crop" | "livestock" — comes directly from the UI button the
            farmer tapped (or the API caller). No ML model involved.
    """
    if domain not in VALID_DOMAINS:
        raise ValueError(f"domain must be one of {VALID_DOMAINS}, got {domain!r}")

    expert_name = "Crop Disease & Pest Expert" if domain == "crop" else "Livestock Health & Behavior Expert"
    logger.debug("Detected task -> %s -> Expert selected: %s", domain, expert_name)

    if domain == "crop":
        return run_crop_expert(image_path, mode=mode)
    return run_livestock_expert(image_path, mode=mode)


if __name__ == "__main__":
    import argparse
    import json

    p = argparse.ArgumentParser()
    p.add_argument("domain", choices=VALID_DOMAINS)
    p.add_argument("image_path")
    args = p.parse_args()
    print(json.dumps(route(args.domain, args.image_path), indent=2))


def detect_domain(image_path: str, mode: str = None) -> dict:
    """Only the router decision (no expert run): {"domain": crop|livestock|none, "scores": {...}, "method": ...}.

    Used by Kisan Saathi to catch "I said cow but sent a leaf" BEFORE a diagnosis is run and saved.
    """
    from src.zone1_edge import config
    if mode == "mock" or config.EXPERT_MODE == "mock":
        name = image_path.lower()
        if any(w in name for w in ["crop", "tomato", "potato", "maize", "pepper", "plant", "leaf"]):
            return {"domain": "crop", "scores": {}, "method": "filename"}
        if any(w in name for w in ["livestock", "cow", "cattle", "animal", "health", "goat", "buffalo"]):
            return {"domain": "livestock", "scores": {}, "method": "filename"}
        return {"domain": "none", "scores": {}, "method": "filename"}
    try:
        domain, scores = _clip_domain(image_path)
        return {"domain": domain, "scores": scores, "method": "clip"}
    except Exception as e:  # noqa: BLE001
        logger.warning("Semantic router failed (%s), falling back to heuristic.", e)
        return detect_domain(image_path, mode="mock")
