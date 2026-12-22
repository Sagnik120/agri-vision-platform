# Benchmarks

All numbers are real runs on an Apple M5 laptop (CPU only). Each latency is the median of 3 runs, with a fixed
thread count and warm-up excluded. Raw JSON and Markdown tables are in [`results/`](results/).

| script | what it measures | headline |
|---|---|---|
| `expert_reuse_bench.py` | per-request cost of constructing the vision expert vs reusing it | **832 → 14.1 ms p50 (59×)** after caching |
| `onnx_bench.py` | PyTorch vs ONNX Runtime FP32 vs INT8 (static QDQ), latency + accuracy on 760 PlantVillage test images | **17.8 → 2.6 → 1.32 ms p50**, accuracy 0.926 → 0.926 → 0.930, size 9.2 → 2.7 MB |
| `api_load.py` | FastAPI under steady and 4× spike load; starts its own server on throwaway storage, mock cloud (no paid calls) | real-model diagnose: **28 RPS, p50 138 ms, p99 204 ms, 0% errors** per worker |

```bash
pip install -r requirements-eval.txt
python eval/fetch_eval_data.py           # once: public eval images
python bench/expert_reuse_bench.py
python bench/onnx_bench.py --threads 4 --runs 3
python bench/api_load.py --users 4 --duration 15 --runs 3 --expert-mode real
python bench/api_load.py --users 8 --duration 10 --runs 3 --expert-mode mock
```

Notes
- `load RSS MB` in `onnx_bench` is an RSS delta inside one process. ONNX Runtime memory-maps weights, so the
  number is unreliable for ORT. Use `model MB` for footprint comparisons.
- The ONNX benchmark uses a public MobileNetV2 PlantVillage model (same family and size as our fine-tuned MobileNetV3
  experts, which are not in the repo). Re-run against `models_cache/moe/*/model.onnx` on the training machine.
