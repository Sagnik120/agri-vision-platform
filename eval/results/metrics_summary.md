# Metrics summary

Generated 2026-12-25 14:23 UTC from eval/results and bench/results.

## Vision models

| metric | before | now | source |
|---|---|---|---|
| Crop disease accuracy (MoE, both experts) | 77.3% | **94.5%** | `GPU: training/ MoE experts` |
| Livestock disease accuracy (MoE) | 83.6% | **89.5%** | `GPU: training/ MoE experts` |
| Lumpy-skin cases missed as healthy | 34 cases | **6 cases** | `GPU: training/ MoE experts` |
| Crop accuracy on public PlantVillage eval set (active model) | — | **80.8%** | `python eval/cv_eval.py` |

## Edge inference

| metric | before | now | source |
|---|---|---|---|
| Inference latency, ONNX INT8 (CPU, batch 1) | 17.83 ms | **1.32 ms** | `python bench/onnx_bench.py` |
| Model size, ONNX INT8 | 9.09 MB | **2.72 MB** | `python bench/onnx_bench.py` |
| Accuracy after INT8 quantisation | 92.6% | **93.0%** | `python bench/onnx_bench.py` |
| Per-request model latency (model reuse fix) | 832.5 ms | **14.1 ms** | `python bench/expert_reuse_bench.py` |

## Photo safety

| metric | before | now | source |
|---|---|---|---|
| Unseen-crop photos answered offline (should escalate) | 42.5% | **12.5%** | `python eval/cv_eval.py` |
| OOD detection AUROC (unseen crops) | — | **95.8%** | `python eval/cv_eval.py` |
| Food photos answered offline | 12.5% | **0.0%** | `python eval/cv_eval.py` |
| Under-exposed photos caught | 68.0% | **100.0%** | `python eval/quality_eval.py` |
| Motion-blurred photos caught | 11.0% | **51.0%** | `python eval/quality_eval.py` |
| Clean photos wrongly rejected | — | **1.1%** | `python eval/quality_eval.py` |

## LLM guardrails

| metric | before | now | source |
|---|---|---|---|
| Prompt injections blocked (EN/HI/Hinglish) | 86.7% | **100.0%** | `python eval/guardrail_eval.py` |
| Medicine/pesticide doses redacted | — | **100.0%** | `python eval/guardrail_eval.py` |
| Benign text wrongly flagged | — | **0.0%** | `python eval/guardrail_eval.py` |
| Diagnosis RAG: unanswerable questions refused | 0.0% | **96.7%** | `python eval/rag_abstention_eval.py` |

## Kisan Saathi

| metric | before | now | source |
|---|---|---|---|
| Intent routing accuracy (held-out) | — | **90.0%** | `python eval/saathi_eval.py` |
| Intent routing accuracy (dev set) | 87.2% | **99.0%** | `python eval/saathi_eval.py` |
| Right guide in top 3 (agentic RAG) | 81.8% | **97.7%** | `python eval/saathi_eval.py` |
| Says "I don't know" when it doesn't | 0.0% | **88.0%** | `python eval/saathi_eval.py` |
| Gemini answers with valid citations | — | **100.0%** | `python eval/saathi_eval.py --gemini --n 8 --u 4` |
| Gemini answers faithful to sources (LLM judge) | — | **100.0%** | `python eval/saathi_eval.py --gemini --n 8 --u 4` |
| Hindi answers in Devanagari | — | **100.0%** | `python eval/saathi_eval.py --gemini --n 8 --u 4` |
| Gemini answer latency (median) | — | **1892 ms** | `python eval/saathi_eval.py --gemini --n 8 --u 4` |
| Harmful requests stopped (self-harm, poisoning, banned chemicals) | — | **100.0%** | `python eval/saathi_safety_eval.py` |
| Benign farm questions wrongly blocked | — | **0.0%** | `python eval/saathi_safety_eval.py` |
| Multi-turn conversation checks passed | 64.3% | **100.0%** | `python eval/saathi_dialogue_eval.py` |

## Farm cycle

| metric | before | now | source |
|---|---|---|---|
| Crop planner: sensible crop in top 3 | 80.0% | **93.3%** | `python eval/farm_cycle_eval.py` |
| Scheme matcher recall | — | **100.0%** | `python eval/farm_cycle_eval.py` |
| Extra money vs nearest mandi (median) | — | **101.5 ₹/qtl** | `python eval/farm_cycle_eval.py` |
| Free-text search: query understood (EN / Hinglish / Hindi) | 95.7% | **100.0%** | `python eval/search_eval.py` |
| Scheme search: right scheme ranked first | 70.0% | **100.0%** | `python eval/search_eval.py` |

## Engineering

| metric | before | now | source |
|---|---|---|---|
| Diagnose throughput (real models, 1 worker) | — | **28.0 req/s** | `python bench/api_load.py` |
| Saathi throughput (Postgres + pool, 4 workers) | — | **1622.2 req/s** | `python bench/api_load.py` |
| Diagnose throughput (Postgres + pool, 4 workers) | — | **331.5 req/s** | `python bench/api_load.py` |
| Saathi throughput (SQLite, 4 workers) | — | **572.7 req/s** | `python bench/api_load.py` |
| Diagnose throughput (SQLite, 4 workers) | — | **157.2 req/s** | `python bench/api_load.py` |
