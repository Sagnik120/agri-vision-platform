# Evaluations

Reproducible, offline, no paid APIs. Reports are written to [`results/`](results/).

| script | question | headline (see DESIGN.md for full tables) |
|---|---|---|
| `cv_eval.py` | accuracy, per-class F1, and **does the app refuse what it does not know?** (in-dist vs unseen crops vs food photos, 3-way ablation) | unseen-crop photos answered offline **42.5% → 12.5%**, food **2% → 0%** |
| `quality_eval.py` | does the capture gate reject bad photos and keep good ones? (tune/test split) | under-exposure caught 68% → 100%, motion blur 11% → 51%, clean false-reject 1.05% |
| `rag_eval.py` | retrieval precision/recall/MRR (BM25 vs FAISS vs rerank) | recall@3 0.95–1.0 |
| `rag_abstention_eval.py` | does retrieval refuse questions the KB cannot answer? | 96.7% (BM25) / 100% (FAISS) refused, 0% false refusals *(in-sample thresholds)* |
| `guardrail_eval.py` | red-team: prompt injection (EN/HI/Hinglish), dosage leaks, PII, fake citations | 100% blocked, 0% false positives (first run: 86.7% injection) |
| `run_eval.py` | legacy gold-set check (mock models) | superseded by `cv_eval.py`: its 3 fixture photos are all-black placeholders, which the quality gate correctly rejects |
| `kb_coverage_audit.py` | does every model label have KB / offline advice? | – |

```bash
pip install -r requirements-eval.txt
python eval/fetch_eval_data.py --per-class 20 --far-ood 200      # PlantVillage test split + Food-101 (~170 MB)
python -m training.build_ood_bank                                # coverage-gate bank + calibrated thresholds (TRAIN split)
python -m training.calibrate_conformal                           # conformal qhat (TRAIN split)
make eval
```

Data discipline: OOD bank, softmax threshold and conformal calibration use the PlantVillage **train** split, and
every reported number uses the **test** split. Thresholds that were picked on the reported set itself (RAG abstention,
two injection rules) are labelled in-sample.

## Kisan Saathi v3 evals (offline, no API calls)

| Script | What it measures | Latest |
|---|---|---|
| `eval/saathi_safety_eval.py` | 30 harmful + 40 benign look-alike messages (EN/HI/Hinglish): harmful stopped, benign falsely blocked, latency | 100% stopped, 0% false blocks (v1 baseline 90% / 5% kept as `results/saathi_safety_eval_v1_baseline.*`) |
| `eval/saathi_dialogue_eval.py` | 12 multi-turn dialogues (28 turns): topic jumps, repeat/clarify, slot filling, follow-ups, wrong photo. Dialogue layer on vs `SAATHI_DIALOGUE=off` | turns 64.3% → 100%, dialogues 33.3% → 100% (first run 96.4% kept as `results/saathi_dialogue_eval_v1_first_run.*`) |
| `eval/summarize_metrics.py` | Collects all eval/bench numbers into `results/metrics_summary.{json,md}` (shown in Admin → AI metrics) | — |

Browser E2E (Playwright) lives in `frontend/e2e/`; see `frontend/e2e/`.

### Free-text search eval (`eval/search_eval.py`, offline)

| Metric | Before | Now | n |
|---|---|---|---|
| Query understood (EN / Hinglish / Hindi): exact filter match | 95.7% (first run) | **100%** | 23 |
| Scheme search: right scheme ranked first | 70% (keywords only) | **100%** | 20 |
| Scheme search: right scheme in top 3 | 75% (keywords only) | **100%** | 20 |

In-sample hand labels, with Gemini off. Results are in `eval/results/search_eval.{json,md}`; the first run is kept in
`search_eval_v1_first_run.json`.


## Latest rerun (2026-12-25, offline, Gemini off)

All numbers are collected in [`results/metrics_summary.md`](results/metrics_summary.md).

| Script | Latest |
|---|---|
| `cv_eval.py` | active model 80.8% on the public PlantVillage split (macro-F1 0.77); unseen crops answered offline 12.5%; OOD AUROC 95.8%; food 0% |
| `saathi_eval.py` | intent 99.0% dev / 90.0% held-out; agentic RAG hit@3 97.7%; abstains 88% |
| `saathi_eval.py --gemini --n 8 --u 4` | live run of 2026-12-24 (22 free-tier calls): citations 100%, faithfulness 100%, Hindi 100%, median 1892 ms |
| `saathi_safety_eval.py` · `saathi_dialogue_eval.py` · `guardrail_eval.py` | 100% / 0% false blocks · 100% · no misses |
| `farm_cycle_eval.py` | planner top-3 93.3%; schemes 100% recall; best mandi ≠ highest-price in 46%, ≠ nearest in 55%; median +₹101.5/qtl vs nearest (earlier run: +₹76) |
| `search_eval.py` | 100% understood; right scheme first 100% |

**Live Gemini block is preserved.** An offline `saathi_eval.py` run (without `--gemini`) no longer overwrites the last live result. It copies it over with `"carried_over": true`, so the quota is spent only when you explicitly rerun with `--gemini` (serial, under 8 requests/min).

Benchmarks (`bench/`) were not rerun; their code is unchanged since the 2026-12-22/23 runs.
