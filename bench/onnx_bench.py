"""
onnx_bench.py — PyTorch vs ONNX Runtime FP32 vs ONNX Runtime INT8 (static QDQ) on CPU.

Model: linkanjarad/mobilenet_v2_1.0_224-plant-disease-identification (a real 38-class PlantVillage
MobileNetV2, the same family/size as the project's fine-tuned MobileNetV3 experts, and cached locally).
Data: the 760-image PlantVillage eval set (python eval/fetch_eval_data.py). Its label order equals the
model's id2label order, so accuracy is measured, not assumed.

Fixed environment: batch size 1, `--threads` intra-op threads for every backend, warm-up excluded,
same preprocessed tensors for every backend. Each latency number is the median over `--runs` runs.
INT8 calibration uses a disjoint slice (even indices) and accuracy is reported on all images.

    python bench/onnx_bench.py --threads 4 --runs 3
Report -> bench/results/onnx_bench.json (+ .md)
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import platform
import re
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np  # noqa: E402

MODEL_ID = "linkanjarad/mobilenet_v2_1.0_224-plant-disease-identification"
PV_REPO = "BrandonFors/Plant-Diseases-PlantVillage-Dataset"
OUT = Path("bench/results")
WORK = Path("models_cache/bench")


def rss_mb() -> float:
    import psutil
    return psutil.Process().memory_info().rss / 1e6


def pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(q * (len(xs) - 1))))]


def load_data():
    from datasets import load_dataset_builder
    from PIL import Image
    from transformers import AutoImageProcessor

    names = load_dataset_builder(PV_REPO).info.features["label"].names
    folder_to_idx = {re.sub(r"[^A-Za-z0-9_]+", "_", n).strip("_"): i for i, n in enumerate(names)}
    try:
        proc = AutoImageProcessor.from_pretrained(MODEL_ID)
    except ValueError:  # this checkpoint ships no preprocessor_config.json -> library defaults for MobileNetV2
        from transformers import MobileNetV2ImageProcessor
        proc = MobileNetV2ImageProcessor()
    xs, ys = [], []
    for f in sorted(Path("data/eval/plantvillage").glob("*/*.jpg")):
        x = proc(images=Image.open(f).convert("RGB"), return_tensors="np")["pixel_values"].astype(np.float32)
        xs.append(x)
        ys.append(folder_to_idx[f.parent.name])
    if not xs:
        raise SystemExit("No eval data. Run: python eval/fetch_eval_data.py")
    return xs, np.array(ys)


def time_backend(run_one, xs, runs: int, n_lat: int):
    lat_sets = []
    for _ in range(runs):
        ts = []
        for x in xs[:n_lat]:
            t = time.perf_counter()
            run_one(x)
            ts.append((time.perf_counter() - t) * 1000)
        lat_sets.append(ts)
    return {"p50_ms": round(statistics.median(pct(t, 0.5) for t in lat_sets), 2),
            "p95_ms": round(statistics.median(pct(t, 0.95) for t in lat_sets), 2),
            "throughput_img_s": round(statistics.median(1000 * len(t) / sum(t) for t in lat_sets), 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--n-latency", type=int, default=200)
    a = ap.parse_args()

    import onnxruntime as ort
    import torch
    from transformers import AutoModelForImageClassification

    torch.set_num_threads(a.threads)
    xs, ys = load_data()
    WORK.mkdir(parents=True, exist_ok=True)
    results = {}

    # --- PyTorch eager FP32 -------------------------------------------------------------
    gc.collect()
    m0 = rss_mb()
    model = AutoModelForImageClassification.from_pretrained(MODEL_ID).eval()
    with torch.inference_mode():
        model(pixel_values=torch.from_numpy(xs[0]))
    torch_mem = rss_mb() - m0

    def torch_run(x):
        with torch.inference_mode():
            return model(pixel_values=torch.from_numpy(x)).logits.numpy()

    with torch.inference_mode():
        torch_pred = np.array([int(torch_run(x).argmax()) for x in xs])
    results["pytorch_fp32"] = {**time_backend(torch_run, xs, a.runs, a.n_latency),
                               "accuracy": round(float((torch_pred == ys).mean()), 4),
                               "agreement_with_pytorch": 1.0, "load_rss_mb": round(torch_mem, 1),
                               "model_mb": round(sum(p.numel() * p.element_size() for p in model.parameters()) / 1e6, 2)}

    # --- export ONNX ---------------------------------------------------------------------
    fp32_path = WORK / "plant_mnv2_fp32.onnx"

    class Wrapper(torch.nn.Module):
        def __init__(self, m):
            super().__init__()
            self.m = m

        def forward(self, pixel_values):
            return self.m(pixel_values=pixel_values).logits

    torch.onnx.export(Wrapper(model), (torch.from_numpy(xs[0]),), str(fp32_path), input_names=["pixel_values"],
                      output_names=["logits"], opset_version=17, dynamo=False,
                      dynamic_axes={"pixel_values": {0: "b"}, "logits": {0: "b"}})
    gc.collect()

    # --- INT8 static QDQ (calibrated on even-index images) ----------------------------------
    from onnxruntime.quantization import (CalibrationDataReader, QuantFormat, QuantType, quantize_static)
    from onnxruntime.quantization.shape_inference import quant_pre_process

    class Reader(CalibrationDataReader):
        def __init__(self, data):
            self.it = iter({"pixel_values": x} for x in data)

        def get_next(self):
            return next(self.it, None)

    pre_path = WORK / "plant_mnv2_fp32_pre.onnx"
    int8_path = WORK / "plant_mnv2_int8.onnx"
    quant_pre_process(str(fp32_path), str(pre_path))
    quantize_static(str(pre_path), str(int8_path), Reader(xs[0::2][:200]), quant_format=QuantFormat.QDQ,
                    per_channel=True, activation_type=QuantType.QUInt8, weight_type=QuantType.QInt8)

    for name, path in (("onnxruntime_fp32", fp32_path), ("onnxruntime_int8", int8_path)):
        gc.collect()
        m0 = rss_mb()
        so = ort.SessionOptions()
        so.intra_op_num_threads = a.threads
        so.inter_op_num_threads = 1
        so.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        sess = ort.InferenceSession(str(path), so, providers=["CPUExecutionProvider"])
        sess.run(None, {"pixel_values": xs[0]})
        mem = rss_mb() - m0

        def ort_run(x, s=sess):
            return s.run(None, {"pixel_values": x})[0]

        pred = np.array([int(ort_run(x).argmax()) for x in xs])
        results[name] = {**time_backend(ort_run, xs, a.runs, a.n_latency),
                         "accuracy": round(float((pred == ys).mean()), 4),
                         "agreement_with_pytorch": round(float((pred == torch_pred).mean()), 4),
                         "load_rss_mb": round(mem, 1), "model_mb": round(path.stat().st_size / 1e6, 2)}
        del sess

    base = results["pytorch_fp32"]["p50_ms"]
    for r in results.values():
        r["speedup_vs_pytorch_p50"] = round(base / r["p50_ms"], 2)
    rep = {"model": MODEL_ID, "n_images_accuracy": len(xs), "n_images_latency": min(a.n_latency, len(xs)),
           "threads": a.threads, "runs": a.runs, "batch": 1,
           "machine": f"{platform.machine()} {platform.system()} {platform.processor() or ''}".strip(),
           "torch": torch.__version__, "onnxruntime": ort.__version__, "results": results}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "onnx_bench.json").write_text(json.dumps(rep, indent=1))
    lines = [f"# CPU inference benchmark — {MODEL_ID}\n",
             f"{rep['machine']}, {a.threads} threads, batch 1, median of {a.runs} runs over {rep['n_images_latency']} images; "
             f"accuracy on {len(xs)} PlantVillage test images.\n",
             "| backend | p50 ms | p95 ms | img/s | speed-up | accuracy | agree w/ PyTorch | model MB | load RSS MB |",
             "|---|---|---|---|---|---|---|---|---|"]
    for k, r in results.items():
        lines.append(f"| {k} | {r['p50_ms']} | {r['p95_ms']} | {r['throughput_img_s']} | {r['speedup_vs_pytorch_p50']}x | "
                     f"{r['accuracy']} | {r['agreement_with_pytorch']} | {r['model_mb']} | {r['load_rss_mb']} |")
    (OUT / "onnx_bench.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    main()
