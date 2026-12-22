"""
build_ood_bank.py — build the coverage-gate support bank (CLIP embeddings of TRAINING images) + tau.

Only classes inside the active crop expert's label space are used (that is the point: the bank describes
what the expert knows). Data: PlantVillage *train* split (never the test split used by eval/cv_eval.py).

    python -m training.build_ood_bank --per-class 40 --calib-per-class 20 --tpr 0.95

Per supported class: `per-class` images go into the bank; a disjoint `calib-per-class` images are scored
against the bank, and tau is the (1 - tpr) quantile of their kNN similarities (so ~tpr of in-distribution
images are accepted). Output: MODEL_CACHE_DIR/ood_bank_crop.npz (a few hundred KB).
"""

from __future__ import annotations

import argparse
import io
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

PV_REPO = "BrandonFors/Plant-Diseases-PlantVillage-Dataset"
SHARDS = ("data/train-00000-of-00002.parquet", "data/train-00001-of-00002.parquet")


def active_crop_model_labels() -> tuple[list[str], str]:
    from src.zone1_edge.moe import moe_expert
    if moe_expert.moe_enabled("crop", None):
        from src.zone1_edge.moe.expert_groups import DOMAIN_GROUPS
        return [lbl for grp in DOMAIN_GROUPS["crop"].values() for lbl in grp], "moe"
    from src.zone1_edge.experts.crop_expert import get_expert
    e = get_expert("real")
    id2label = e._hf_pipeline.model.config.id2label
    return list(id2label.values()), str(e._active_model_id)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=40)
    ap.add_argument("--calib-per-class", type=int, default=20)
    ap.add_argument("--k", type=int, default=1)
    ap.add_argument("--tpr", type=float, default=0.95)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    import pyarrow.parquet as pq
    from datasets import load_dataset_builder
    from huggingface_hub import hf_hub_download
    from PIL import Image

    from src.zone1_edge import config
    from src.zone1_edge.multimodal.coverage_gate import bank_path, knn_similarity, species_of
    from src.zone1_edge.semantic import clip_zero_shot as clip

    model_labels, model_id = active_crop_model_labels()
    supported = {species_of(lbl) for lbl in model_labels}
    names = load_dataset_builder(PV_REPO).info.features["label"].names
    wanted = {i for i, n in enumerate(names) if species_of(n) in supported}
    print(f"model={model_id} supported species={sorted(supported)} -> {len(wanted)} PlantVillage classes")

    import tempfile

    from src.zone1_edge.experts.crop_expert import get_expert
    from src.zone1_edge.moe import moe_expert
    use_moe = moe_expert.moe_enabled("crop", None)

    def expert_top1(img) -> float:
        with tempfile.NamedTemporaryFile(suffix=".jpg") as f:
            img.convert("RGB").save(f.name)
            out = moe_expert.run("crop", f.name) if use_moe else get_expert("real").predict(f.name)
        return float(out["confidence"])

    rng = random.Random(a.seed)
    bank, bank_labels, calib, calib_top1 = [], [], [], []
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
            pick = rng.sample(idx, min(len(idx), a.per_class + a.calib_per_class))
            rows = table.take(pick).to_pylist()
            for j, row in enumerate(rows):
                img = Image.open(io.BytesIO(row["image"]["bytes"]))
                e = clip.image_embedding(img)[0].detach().numpy().astype("float32")
                if j < a.per_class:
                    bank.append(e)
                    bank_labels.append(names[lab])
                else:
                    calib.append(e)
                    calib_top1.append(expert_top1(img))
            print(f"  {names[lab]}: bank {min(len(rows), a.per_class)}, calib {max(0, len(rows) - a.per_class)}")
    if not bank:
        raise SystemExit("No supported classes found in PlantVillage for this model.")
    emb = np.stack(bank)
    sims = sorted(knn_similarity(c, emb, a.k)[0] for c in calib)
    tau = float(np.quantile(sims, 1 - a.tpr)) if sims else 0.0
    # Model-specific max-softmax threshold, same recipe: accept ~tpr of in-distribution calibration images.
    msp_tau = float(np.quantile(calib_top1, 1 - a.tpr)) if calib_top1 else 0.0
    out = bank_path("crop")
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, emb=emb, labels=np.array(bank_labels), tau=tau, k=a.k, model=model_id,
                        msp_tau=msp_tau)
    meta = {"model": model_id, "bank": len(bank), "calib": len(calib), "k": a.k, "tpr_target": a.tpr,
            "tau": round(tau, 4), "msp_tau": round(msp_tau, 4), "calib_similarity_min_median": [round(sims[0], 4), round(sims[len(sims) // 2], 4)]}
    (config.MODEL_CACHE_DIR / "ood_bank_crop.meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta))


if __name__ == "__main__":
    main()
