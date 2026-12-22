"""
livestock_expert.py — Person A, Zone 1.

Loads a pretrained cattle-disease-style HF image-classification model
(EfficientNet-B3 class) and returns predictions in the frozen contract shape
(instructions/contract.md #1):

    {"domain":"livestock", "input_type":"image", "prediction": str,
     "confidence": float, "top_k": [[label, prob], ...]}

If no cattle-specific checkpoint is available in time (per the plan), a
general-purpose vision backbone is loaded instead and its output classes are
treated as opaque labels — relabel them in knowledge/local_advisories.json.

Usage:
    python -m src.zone1_edge.experts.livestock_expert path/to/image.jpg
"""

from __future__ import annotations

import functools

import json
import sys

from src.zone1_edge import config
from src.zone1_edge.experts.base_image_expert import BaseImageExpert

# Fallback label set used ONLY by the mock predictor.
LIVESTOCK_MOCK_LABELS = [
    "lumpy_skin_disease",
    "foot_and_mouth_disease",
    "healthy",
    "mastitis_suspected",
    "abnormal_temperature",
]


# Zero-shot (CLIP) prompts -> DB IDs. Several prompts per disease, each describing a visible sign;
# scores are averaged per disease. With one generic prompt each, a whole-cow photo of foot-and-mouth
# disease (drool, mouth blisters) scored as lumpy skin disease. Used only while the fine-tuned
# ONNX experts (models_cache/moe) are absent.
LIVESTOCK_ZERO_SHOT_MAP = {
    "a photo of a cow with lumpy skin disease": "lumpy_skin_disease",
    "a cow covered in many round raised skin nodules and lumps": "lumpy_skin_disease",
    "close-up of cattle skin with firm circular bumps all over the body": "lumpy_skin_disease",
    "a photo of a cow with foot and mouth disease": "foot_and_mouth_disease",
    "a cow drooling saliva with blisters and sores on its mouth and tongue": "foot_and_mouth_disease",
    "close-up of a cow's hoof with blisters and sores between the claws": "foot_and_mouth_disease",
    "ulcers and lesions on a cow's tongue, lips and gums": "foot_and_mouth_disease",
    "a photo of a completely healthy cow": "healthy",
    "a healthy cow with smooth clean skin standing in a field": "healthy",
}


class LivestockExpert(BaseImageExpert):
    domain = "livestock"
    model_candidates = config.LIVESTOCK_MODEL_CANDIDATES
    local_dir = config.LIVESTOCK_MODEL_LOCAL_DIR
    labels = LIVESTOCK_MOCK_LABELS
    zero_shot_map = LIVESTOCK_ZERO_SHOT_MAP


@functools.lru_cache(maxsize=4)
def get_expert(mode: str | None = None) -> "LivestockExpert":
    """One loaded model per process and mode. Constructing it per request reloaded the HF weights on
    every diagnosis (measured: bench/expert_reuse_bench.py, ~830 ms -> see bench/RESULTS.md)."""
    return LivestockExpert(mode=mode)


def run(image_path: str, mode: str = None) -> dict:
    return get_expert(mode or config.EXPERT_MODE).predict(image_path)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python -m src.zone1_edge.experts.livestock_expert <image_path>")
        sys.exit(1)
    out = run(sys.argv[1])
    print(json.dumps(out, indent=2))
