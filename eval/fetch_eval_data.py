"""
fetch_eval_data.py — download a small, fixed, class-balanced evaluation set (free, public, no API key).

  in-distribution : PlantVillage *test* split (BrandonFors/Plant-Diseases-PlantVillage-Dataset, 38 classes),
                    N images per class, sampled with a fixed seed -> data/eval/plantvillage/<class>/
  far-OOD         : Food-101 validation images (ethz/food101) -> data/eval/ood_far/
                    (phone photos that are clearly not a crop or animal)

    python eval/fetch_eval_data.py --per-class 20 --far-ood 200

The PlantVillage test parquet is ~170 MB and is cached by huggingface_hub. Re-running is idempotent.
"""

from __future__ import annotations

import argparse
import io
import random
import re
from pathlib import Path

OUT = Path("data/eval")
PV_REPO = "BrandonFors/Plant-Diseases-PlantVillage-Dataset"


def fetch_plantvillage(per_class: int, seed: int) -> None:
    import pyarrow.parquet as pq
    from huggingface_hub import hf_hub_download
    from PIL import Image

    path = hf_hub_download(PV_REPO, "data/test-00000-of-00001.parquet", repo_type="dataset")
    from datasets import load_dataset_builder
    names = load_dataset_builder(PV_REPO).info.features["label"].names
    table = pq.read_table(path, columns=["label"])
    labels = table.column("label").to_pylist()
    by_cls: dict[int, list[int]] = {}
    for i, lab in enumerate(labels):
        by_cls.setdefault(lab, []).append(i)
    rng = random.Random(seed)
    chosen = sorted(i for idx in by_cls.values() for i in rng.sample(idx, min(per_class, len(idx))))
    full = pq.read_table(path).take(chosen).to_pylist()
    n = 0
    for row_idx, row in zip(chosen, full):
        cls = re.sub(r"[^A-Za-z0-9_]+", "_", names[row["label"]]).strip("_")
        d = OUT / "plantvillage" / cls
        d.mkdir(parents=True, exist_ok=True)
        img = row["image"]
        Image.open(io.BytesIO(img["bytes"])).convert("RGB").save(d / f"{row_idx}.jpg", quality=95)
        n += 1
    print(f"PlantVillage: {n} images, {len(by_cls)} classes -> {OUT / 'plantvillage'}")


def fetch_far_ood(n: int, seed: int) -> None:
    from datasets import load_dataset

    d = OUT / "ood_far"
    d.mkdir(parents=True, exist_ok=True)
    ds = load_dataset("ethz/food101", split="validation", streaming=True).shuffle(seed=seed, buffer_size=1000)
    k = 0
    for item in ds:
        item["image"].convert("RGB").save(d / f"food_{k:04d}.jpg", quality=95)
        k += 1
        if k >= n:
            break
    print(f"Far-OOD: {k} images -> {d}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=20)
    ap.add_argument("--far-ood", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    fetch_plantvillage(a.per_class, a.seed)
    if a.far_ood:
        fetch_far_ood(a.far_ood, a.seed)
