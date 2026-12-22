"""
calibrate_conformal.py — fit split-conformal qhat (LAC) for the active crop expert.

Calibration images: PlantVillage TRAIN split, classes inside the expert's label space, disjoint from the
OOD bank images (different seed offset) and from the test images used by eval/cv_eval.py.
Score = 1 - p(true class); a true class missing from the expert's (truncated) top-k scores 1.0, which is
conservative (it can only enlarge sets, never break the coverage guarantee).

    python -m training.calibrate_conformal --per-class 30 --alpha 0.1
Writes MODEL_CACHE_DIR/conformal.json -> {"crop": {"qhat", "alpha", "n", "model"}}; read by
src/zone1_edge/multimodal/uncertainty.prediction_set. Coverage/set size on the test split: eval/cv_eval.py.
"""

from __future__ import annotations

import argparse
import io
import json
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

PV_REPO = "BrandonFors/Plant-Diseases-PlantVillage-Dataset"
SHARDS = ("data/train-00000-of-00002.parquet", "data/train-00001-of-00002.parquet")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=30)
    ap.add_argument("--alpha", type=float, default=0.1)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()

    import pyarrow.parquet as pq
    from datasets import load_dataset_builder
    from huggingface_hub import hf_hub_download
    from PIL import Image

    from src.zone1_edge import config
    from src.zone1_edge.knowledge.label_aliases import normalize_condition
    from src.zone1_edge.multimodal import uncertainty
    from src.zone1_edge.task_router.task_router import run_crop_expert
    from training.build_ood_bank import active_crop_model_labels

    model_labels, model_id = active_crop_model_labels()
    label_space = {normalize_condition(lbl) for lbl in model_labels}
    names = load_dataset_builder(PV_REPO).info.features["label"].names
    wanted = {i for i, n in enumerate(names) if normalize_condition(n) in label_space}
    from src.zone1_edge.multimodal.coverage_gate import species_of
    supported = {species_of(lbl) for lbl in model_labels}
    wanted = {i for i in wanted if species_of(names[i]) in supported}

    rng = random.Random(a.seed)
    p_true = []
    for shard in SHARDS:
        path = hf_hub_download(PV_REPO, shard, repo_type="dataset")
        labels = pq.read_table(path, columns=["label"]).column("label").to_pylist()
        by_cls: dict[int, list[int]] = {}
        for i, lab in enumerate(labels):
            if lab in wanted:
                by_cls.setdefault(lab, []).append(i)
        if not by_cls:
            continue
        table = pq.read_table(path)
        for lab, idx in by_cls.items():
            for row in table.take(rng.sample(idx, min(len(idx), a.per_class))).to_pylist():
                with tempfile.NamedTemporaryFile(suffix=".jpg") as f:
                    Image.open(io.BytesIO(row["image"]["bytes"])).convert("RGB").save(f.name)
                    out = run_crop_expert(f.name, mode="real")
                truth = normalize_condition(names[lab])
                probs = {normalize_condition(lbl): float(p) for lbl, p in out["top_k"]}
                p_true.append(probs.get(truth, 0.0))
    qhat = uncertainty.calibrate_lac(p_true, alpha=a.alpha)
    path = config.MODEL_CACHE_DIR / "conformal.json"
    data = json.loads(path.read_text()) if path.exists() else {}
    data["crop"] = {"qhat": round(qhat, 6), "alpha": a.alpha, "n": len(p_true), "model": model_id}
    path.write_text(json.dumps(data, indent=1))
    print(json.dumps(data["crop"]))


if __name__ == "__main__":
    main()
