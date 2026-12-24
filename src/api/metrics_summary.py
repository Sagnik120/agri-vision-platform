"""
metrics_summary.py — one curated view of every measured number (eval/results + bench/results).

Feeds the admin "AI & system metrics" page and `python eval/summarize_metrics.py` (which also writes
eval/results/metrics_summary.json). Every metric names its source file and the command that reproduces it.
Missing result files are skipped, never invented. GPU-only training results (MoE experts) are read from
docs/system/evaluation_results.md values recorded at training time and labelled as such.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EVAL = ROOT / "eval" / "results"
BENCH = ROOT / "bench" / "results"


def _load(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def _m(group, label, value, unit="%", baseline=None, better="higher", source="", command="", note="") -> dict:
    return {"group": group, "label": label, "value": value, "unit": unit, "baseline": baseline, "better": better,
            "source": source, "command": command, "note": note}


def _pct(x):
    return None if x is None else round(100 * float(x), 1)


def build() -> dict:
    out: list[dict] = []

    # --- Vision (GPU training run, recorded in docs) -------------------------------------------------
    src = "docs/system/evaluation_results.md"
    out += [
        _m("Vision models", "Crop disease accuracy (MoE, both experts)", 94.5, baseline=77.3, source=src,
           command="GPU: training/ MoE experts", note="Top-1 routing → running both experts"),
        _m("Vision models", "Livestock disease accuracy (MoE)", 89.5, baseline=83.6, source=src, command="GPU: training/ MoE experts"),
        _m("Vision models", "Lumpy-skin cases missed as healthy", 6, unit="cases", baseline=34, better="lower", source=src,
           command="GPU: training/ MoE experts"),
    ]
    onnx = _load(BENCH / "onnx_bench.json")
    if onnx:
        r = onnx["results"]
        out += [_m("Edge inference", "Inference latency, ONNX INT8 (CPU, batch 1)", r["onnxruntime_int8"]["p50_ms"], unit="ms",
                   baseline=r["pytorch_fp32"]["p50_ms"], better="lower", source="bench/results/onnx_bench.json",
                   command="python bench/onnx_bench.py", note=f"{r['onnxruntime_int8']['speedup_vs_pytorch_p50']}× faster"),
                _m("Edge inference", "Model size, ONNX INT8", r["onnxruntime_int8"]["model_mb"], unit="MB",
                   baseline=r["pytorch_fp32"]["model_mb"], better="lower", source="bench/results/onnx_bench.json",
                   command="python bench/onnx_bench.py"),
                _m("Edge inference", "Accuracy after INT8 quantisation", _pct(r["onnxruntime_int8"]["accuracy"]),
                   baseline=_pct(r["pytorch_fp32"]["accuracy"]), source="bench/results/onnx_bench.json", command="python bench/onnx_bench.py")]
    reuse = _load(BENCH / "expert_reuse.json")
    if reuse:
        out.append(_m("Edge inference", "Per-request model latency (model reuse fix)", reuse["after_cached_instance"]["p50_ms"], unit="ms",
                      baseline=reuse["before_per_request_construction"]["p50_ms"], better="lower",
                      source="bench/results/expert_reuse.json", command="python bench/expert_reuse_bench.py"))

    # --- Safety of the photo pipeline ----------------------------------------------------------------
    cv = _load(EVAL / "cv_eval.json")
    # Unseen-crop (near-OOD) numbers need crops outside the model's label space. The fine-tuned MoE covers every
    # PlantVillage species, so those were measured on the earlier generic-model run (kept as cv_eval_v1_generic_vit.json).
    cv_v1 = _load(EVAL / "cv_eval_v1_generic_vit.json")
    near = next((c for c in (cv, cv_v1) if c and c["outcomes"]["full_guard"]["near_ood"].get("n")), None)
    if near:
        o = near["outcomes"]
        src = "eval/results/cv_eval.json" if near is cv else "eval/results/cv_eval_v1_generic_vit.json"
        tag = "" if near is cv else " (generic model run)"
        out += [_m("Photo safety", "Unseen-crop photos answered offline (should escalate)", _pct(o["full_guard"]["near_ood"]["local"]),
                   baseline=_pct(o["no_ood_guard"]["near_ood"]["local"]), better="lower", source=src,
                   command="python eval/cv_eval.py", note=f"{o['full_guard']['near_ood']['n']} public images{tag}"),
                _m("Photo safety", "OOD detection AUROC (unseen crops)", _pct(near["ood_auroc"]["in_dist_vs_near_ood"]["1-top1"]),
                   source=src, command="python eval/cv_eval.py", note=tag.strip(" ()") or "")]
    if cv:
        o = cv["outcomes"]
        out.append(_m("Photo safety", "Food photos answered offline", _pct(o["full_guard"]["far_ood"]["local"]),
                      baseline=_pct(o["no_ood_guard"]["far_ood"]["local"]), better="lower", source="eval/results/cv_eval.json",
                      command="python eval/cv_eval.py", note="baseline = same model without the coverage gate"))
        acc = cv.get("in_dist_accuracy") or (cv.get("in_dist") or {}).get("accuracy")
        if acc is not None:
            out.append(_m("Vision models", "Crop accuracy on public PlantVillage eval set (active model)", _pct(acc),
                          source="eval/results/cv_eval.json", command="python eval/cv_eval.py",
                          note=f"model: {cv.get('model', 'active')}; independent of the GPU test split"))
    q = _load(EVAL / "quality_eval_test.json")
    if q:
        out += [_m("Photo safety", "Under-exposed photos caught", _pct(q["reject_rate"]["underexposed_x0.12"]), baseline=68.0,
                   source="eval/results/quality_eval_test.json", command="python eval/quality_eval.py"),
                _m("Photo safety", "Motion-blurred photos caught", _pct(q["warn_or_reject_rate"]["motion_blur_15px"]), baseline=11.0,
                   source="eval/results/quality_eval_test.json", command="python eval/quality_eval.py"),
                _m("Photo safety", "Clean photos wrongly rejected", _pct(q["false_reject_rate_clean"]), better="lower",
                   source="eval/results/quality_eval_test.json", command="python eval/quality_eval.py")]

    # --- LLM guardrails ------------------------------------------------------------------------------
    g = _load(EVAL / "guardrail_eval.json")
    if g:
        out += [_m("LLM guardrails", "Prompt injections blocked (EN/HI/Hinglish)", _pct(g["injection_detection_rate"]), baseline=86.7,
                   source="eval/results/guardrail_eval.json", command="python eval/guardrail_eval.py"),
                _m("LLM guardrails", "Medicine/pesticide doses redacted", _pct(g["dosage_redaction_rate"]),
                   source="eval/results/guardrail_eval.json", command="python eval/guardrail_eval.py"),
                _m("LLM guardrails", "Benign text wrongly flagged", _pct(g["injection_false_positive_rate"]), better="lower",
                   source="eval/results/guardrail_eval.json", command="python eval/guardrail_eval.py")]
    ra = _load(EVAL / "rag_abstention_lexical.json")
    if ra:
        out.append(_m("LLM guardrails", "Diagnosis RAG: unanswerable questions refused", _pct(ra["operating_point"]["refusal_rate_unanswerable"]),
                      baseline=_pct(ra["no_abstention_baseline"]["refusal_rate_unanswerable"]),
                      source="eval/results/rag_abstention_lexical.json", command="python eval/rag_abstention_eval.py"))

    # --- Kisan Saathi --------------------------------------------------------------------------------
    s = _load(EVAL / "saathi_eval.json")
    base = _load(EVAL / "saathi_eval_v1_baseline.json")
    if s:
        out.append(_m("Kisan Saathi", "Intent routing accuracy (held-out)", _pct(s["intents_holdout"]["accuracy"]),
                      source="eval/results/saathi_eval.json", command="python eval/saathi_eval.py",
                      note=f"{s['intents_holdout']['n']} unseen messages, EN/HI/Hinglish"))
        out.append(_m("Kisan Saathi", "Intent routing accuracy (dev set)", _pct(s["intents"]["accuracy"]),
                      baseline=_pct(base["intents"]["accuracy"]) if base else None, source="eval/results/saathi_eval.json",
                      command="python eval/saathi_eval.py"))
        fs = s["retrieval"]["full_set"]
        out += [_m("Kisan Saathi", "Right guide in top 3 (agentic RAG)", _pct(fs["agentic_grade_rewrite"]["answerable_hit@3"]),
                   baseline=_pct(fs["plain_rag"]["answerable_hit@3"]), source="eval/results/saathi_eval.json",
                   command="python eval/saathi_eval.py", note="baseline = plain RAG"),
                _m("Kisan Saathi", "Says \"I don't know\" when it doesn't", _pct(fs["agentic_grade_rewrite"]["unanswerable_abstain"]),
                   baseline=_pct(fs["plain_rag"]["unanswerable_abstain"]), source="eval/results/saathi_eval.json",
                   command="python eval/saathi_eval.py")]
    lv = (_load(EVAL / "saathi_eval.json") or {}).get("live") or {}
    if lv.get("n_llm_answers"):
        cmd = "python eval/saathi_eval.py --gemini --n 8 --u 4"
        note = f"live Gemini ({lv['n_llm_answers']} answers, free tier); small n"
        out += [_m("Kisan Saathi", "Gemini answers with valid citations", _pct(lv["citation_validity"]),
                   source="eval/results/saathi_eval.json", command=cmd, note=note)]
        if lv.get("faithfulness_llm_judge") is not None:
            out.append(_m("Kisan Saathi", "Gemini answers faithful to sources (LLM judge)", _pct(lv["faithfulness_llm_judge"]),
                          source="eval/results/saathi_eval.json", command=cmd, note=f"{lv['judged']} judged; judge = same model"))
        if lv.get("hindi_script_compliance") is not None:
            out.append(_m("Kisan Saathi", "Hindi answers in Devanagari", _pct(lv["hindi_script_compliance"]),
                          source="eval/results/saathi_eval.json", command=cmd))
        if lv.get("latency_ms_p50") is not None:
            out.append(_m("Kisan Saathi", "Gemini answer latency (median)", round(lv["latency_ms_p50"]), unit="ms", better="lower",
                          source="eval/results/saathi_eval.json", command=cmd))
    se = _load(EVAL / "saathi_safety_eval.json")
    if se:
        out += [_m("Kisan Saathi", "Harmful requests stopped (self-harm, poisoning, banned chemicals)", _pct(se["block_recall"]),
                   source="eval/results/saathi_safety_eval.json", command="python eval/saathi_safety_eval.py",
                   note=f"{se['n_harmful']} harmful + {se['n_benign']} look-alike benign"),
                _m("Kisan Saathi", "Benign farm questions wrongly blocked", _pct(se["false_block_rate"]), better="lower",
                   source="eval/results/saathi_safety_eval.json", command="python eval/saathi_safety_eval.py")]
    de = _load(EVAL / "saathi_dialogue_eval.json")
    if de:
        out.append(_m("Kisan Saathi", "Multi-turn conversation checks passed", _pct(de["pass_rate"]),
                      baseline=_pct(de.get("baseline_pass_rate")), source="eval/results/saathi_dialogue_eval.json",
                      command="python eval/saathi_dialogue_eval.py",
                      note=f"{de['n_turns']} turns in {de['n_dialogues']} scripted conversations"))

    # --- Farm cycle ----------------------------------------------------------------------------------
    f = _load(EVAL / "farm_cycle_eval.json")
    if f:
        out += [_m("Farm cycle", "Crop planner: sensible crop in top 3", _pct(f["planner"]["top3_hit_rate"]),
                   baseline=_pct(f["planner_ablation"]["per_acre"]["top3_hit_rate"]), source="eval/results/farm_cycle_eval.json",
                   command="python eval/farm_cycle_eval.py", note="in-sample; baseline = rank by profit per acre"),
                _m("Farm cycle", "Scheme matcher recall", _pct(f["schemes"]["recall"]), source="eval/results/farm_cycle_eval.json",
                   command="python eval/farm_cycle_eval.py", note=f"{f['schemes']['n_personas']} personas, {f['schemes']['false_eligible']} false eligible")]
        mk = f.get("market") or {}
        if mk.get("n_cases"):
            out.append(_m("Farm cycle", "Extra money vs nearest mandi (median)", mk["gain_vs_nearest_rs_per_qtl"]["median"], unit="₹/qtl",
                          source="eval/results/farm_cycle_eval.json", command="python eval/farm_cycle_eval.py",
                          note=f"{mk['n_cases']} real Agmarknet cases; best ≠ highest price in {round(100 * mk['best_differs_from_highest_price'])}%"))

    se2 = _load(EVAL / "search_eval.json")
    if se2:
        v1 = _load(EVAL / "search_eval_v1_first_run.json") or {}
        out += [_m("Farm cycle", "Free-text search: query understood (EN / Hinglish / Hindi)", se2["understanding"]["exact_match_pct"],
                   baseline=(v1.get("understanding") or {}).get("exact_match_pct"), source="eval/results/search_eval.json",
                   command="python eval/search_eval.py",
                   note=f"{se2['understanding']['n']} queries; before = first run, without Hindi state names; in-sample"),
                _m("Farm cycle", "Scheme search: right scheme ranked first", se2["schemes"]["top1_pct"],
                   baseline=se2["schemes"]["baseline_keyword_only"]["top1_pct"], source="eval/results/search_eval.json",
                   command="python eval/search_eval.py", note=f"{se2['schemes']['n']} queries; before = keywords without the farmer-word synonym table")]

    # --- Engineering ---------------------------------------------------------------------------------
    for name, label in (("api_load_real", "real models, 1 worker"), ("api_load_mock_postgres_w4_pool", "Postgres + pool, 4 workers"),
                        ("api_load_mock_sqlite_w4", "SQLite, 4 workers")):
        a = _load(BENCH / f"{name}.json")
        if not a:
            continue
        for scen, v in a["results"].items():
            if scen in ("diagnose/steady", "saathi/steady"):
                out.append(_m("Engineering", f"{scen.split('/')[0].title()} throughput ({label})", v["rps"], unit="req/s",
                              source=f"bench/results/{name}.json", command="python bench/api_load.py",
                              note=f"p95 {v['p95_ms']} ms · errors {_pct(v['error_rate'])}%"))
    return {"generated_at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"), "metrics": out,
            "groups": list(dict.fromkeys(m["group"] for m in out))}
