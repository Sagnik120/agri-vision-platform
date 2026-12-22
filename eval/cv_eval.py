"""
cv_eval.py — Zone 1 classifier quality + OOD safety on a fixed public eval set (real model, real numbers).

Data (python eval/fetch_eval_data.py): PlantVillage test images (38 classes) + Food-101 photos.
Each image is put into one of three groups relative to the model under test:

  in_dist  : PlantVillage classes inside the model's label space         -> should be answered
  near_ood : PlantVillage classes the model has never seen (other crops) -> must NOT be answered confidently
  far_ood  : food photos (not a crop at all)                              -> must NOT be answered confidently

For every image the FULL Zone 1 pipeline runs (quality check -> expert -> uncertainty -> fusion -> gate),
twice: with the OOD guard and with it disabled (ablation, one variable changed). Reported:
  * accuracy / macro-F1 / per-class F1 (worst first) on in_dist
  * outcome mix per group: reject | cloud (escalate) | local (answered offline, confidently)
  * unsafe_local_rate = OOD images answered locally (the farmer-facing failure we care about)
  * AUROC of three OOD scores (1 - top1, 1 - margin, entropy): how separable ID vs OOD is at all

    python eval/cv_eval.py                    # model = whatever Zone 1 loads (fine-tuned MoE if present)
    python eval/cv_eval.py --limit-per-class 5

Report -> eval/results/cv_eval.json and .md
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("AGRIVISION_EXPERT_MODE", "real")
os.environ.setdefault("TRANSLATION_ENABLED", "false")

from src.zone1_edge.knowledge.label_aliases import normalize_condition  # noqa: E402

DATA = Path("data/eval")
OUT = Path("eval/results")
RAW_LABELS: list[str] = []


def auroc(pos: list[float], neg: list[float]) -> float | None:
    """P(score_pos > score_neg) (ties = 0.5). pos = OOD, neg = in-dist; higher score = more OOD."""
    if not pos or not neg:
        return None
    allv = sorted([(v, 1) for v in pos] + [(v, 0) for v in neg])
    # rank-sum (Mann-Whitney U) with average ranks for ties
    ranks, i = {}, 0
    rank_sum_pos = 0.0
    while i < len(allv):
        j = i
        while j + 1 < len(allv) and allv[j + 1][0] == allv[i][0]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            if allv[k][1] == 1:
                rank_sum_pos += avg
        i = j + 1
    u = rank_sum_pos - len(pos) * (len(pos) + 1) / 2
    return round(u / (len(pos) * len(neg)), 4)


def f1_table(y_true, y_pred):
    labels = sorted(set(y_true))
    rows = []
    for c in labels:
        tp = sum(t == c and p == c for t, p in zip(y_true, y_pred))
        fp = sum(t != c and p == c for t, p in zip(y_true, y_pred))
        fn = sum(t == c and p != c for t, p in zip(y_true, y_pred))
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        rows.append({"class": c, "precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4),
                     "support": tp + fn})
    return sorted(rows, key=lambda r: r["f1"])


def model_label_space() -> tuple[set[str], str]:
    """Normalised labels the active Zone 1 crop model can output, and a description of that model."""
    from src.zone1_edge.moe import moe_expert
    if moe_expert.moe_enabled("crop", None):
        from src.zone1_edge.moe.expert_groups import DOMAIN_GROUPS
        RAW_LABELS[:] = [lbl for grp in DOMAIN_GROUPS["crop"].values() for lbl in grp]
        labels = {normalize_condition(lbl) for lbl in RAW_LABELS}
        return labels, "fine-tuned MoE (ONNX MobileNetV3 experts)"
    from src.zone1_edge.experts.crop_expert import get_expert
    e = get_expert("real")
    pipe = e._hf_pipeline
    id2label = getattr(getattr(pipe, "model", None), "config", None)
    id2label = getattr(id2label, "id2label", {}) or {}
    RAW_LABELS[:] = list(id2label.values())
    return {normalize_condition(v) for v in id2label.values()}, f"single HF expert {e._active_model_id} ({e._backend})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit-per-class", type=int, default=0)
    ap.add_argument("--far-ood", type=int, default=200)
    a = ap.parse_args()

    from src.zone1_edge.multimodal import uncertainty
    from src.zone1_edge.pipeline import run_zone1_pipeline

    label_space, model_desc = model_label_space()
    from src.zone1_edge.multimodal.coverage_gate import species_of
    supported_species = {species_of(lbl) for lbl in RAW_LABELS}
    items = []
    for cls_dir in sorted((DATA / "plantvillage").iterdir()):
        files = sorted(cls_dir.glob("*.jpg"))
        if a.limit_per_class:
            files = files[: a.limit_per_class]
        true = normalize_condition(cls_dir.name)
        # Group by SPECIES, not by normalised label: label normalisation merges every crop's healthy class
        # into crop_healthy, which would count e.g. apple leaves as "in distribution" for a potato model.
        group = "in_dist" if species_of(cls_dir.name) in supported_species and true in label_space else "near_ood"
        items += [(str(f), true, group) for f in files]
    items += [(str(f), None, "far_ood") for f in sorted((DATA / "ood_far").glob("*.jpg"))[: a.far_ood]]
    if not items:
        raise SystemExit("No eval data. Run: python eval/fetch_eval_data.py")

    real_assess = uncertainty.assess
    VARIANTS = ("full_guard", "softmax_guard_only", "no_ood_guard")
    outcomes = {v: defaultdict(Counter) for v in VARIANTS}
    scores = defaultdict(lambda: defaultdict(list))
    y_true, y_pred, t_ms, conf_sets = [], [], [], []
    failures = []
    for path, true, group in items:
        for variant in VARIANTS:
            os.environ["AGRIVISION_COVERAGE_GATE"] = "on" if variant == "full_guard" else "off"
            if variant == "no_ood_guard":
                uncertainty.assess = lambda tk, d: {**real_assess(tk, d), "ood_suspect": False}
            t = time.perf_counter()
            r = run_zone1_pipeline("crop", path, mode="real")
            if variant == "full_guard":
                t_ms.append((time.perf_counter() - t) * 1000)
            uncertainty.assess = real_assess
            route = r["gate"]["route"]
            outcomes[variant][group][route] += 1
            if variant != "full_guard" or route == "reject":
                continue
            unc = r.get("uncertainty") or {}
            scores[group]["1-top1"].append(1 - unc.get("top1", 0))
            scores[group]["1-margin"].append(1 - unc.get("margin", 0))
            scores[group]["entropy"].append(unc.get("norm_entropy", 1))
            cov = unc.get("coverage") or {}
            if cov.get("available"):
                scores[group]["1-knn_sim"].append(1 - cov["knn_similarity"])
            pred = normalize_condition(r["gate"].get("prediction", ""))
            if group == "in_dist":
                y_true.append(true)
                y_pred.append(pred)
                ps = unc.get("prediction_set") or {}
                conf_sets.append((true in {normalize_condition(x) for x in ps.get("labels", [])},
                                  len(ps.get("labels", [])), bool(ps.get("calibrated"))))
            elif route == "local" and len(failures) < 8:
                failures.append({"image": path, "group": group, "true": true, "predicted": pred,
                                 "top1": unc.get("top1")})

    def mix(c: Counter) -> dict:
        n = sum(c.values()) or 1
        return {k: round(c.get(k, 0) / n, 4) for k in ("reject", "cloud", "local")} | {"n": sum(c.values())}

    report = {
        "model": model_desc,
        "label_space_size": len(label_space),
        "n_images": len(items),
        "groups": {g: sum(1 for *_, gg in items if gg == g) for g in ("in_dist", "near_ood", "far_ood")},
        "in_dist_accuracy": round(sum(t == p for t, p in zip(y_true, y_pred)) / max(len(y_true), 1), 4),
        "in_dist_scored": len(y_true),
        "per_class_worst_first": f1_table(y_true, y_pred),
        "outcomes": {v: {g: mix(c) for g, c in groups.items()} for v, groups in outcomes.items()},
        "ood_auroc": {
            f"in_dist_vs_{g}": {s: auroc(scores[g][s], scores["in_dist"][s]) for s in ("1-top1", "1-margin", "entropy", "1-knn_sim")}
            for g in ("near_ood", "far_ood")
        },
        "pipeline_latency_ms_p50": round(sorted(t_ms)[len(t_ms) // 2], 1) if t_ms else None,
        "unsafe_local_examples": failures,
        "thresholds": {"OOD_MIN_TOP1": uncertainty.OOD_MIN_TOP1, "OOD_MIN_MARGIN": uncertainty.OOD_MIN_MARGIN,
                       "OOD_MAX_NORM_ENTROPY": uncertainty.OOD_MAX_NORM_ENTROPY},
    }
    if conf_sets:
        report["conformal_in_dist"] = {
            "calibrated": all(c for *_, c in conf_sets),
            "empirical_coverage": round(sum(h for h, _, _ in conf_sets) / len(conf_sets), 4),
            "mean_set_size": round(sum(n for _, n, _ in conf_sets) / len(conf_sets), 3),
            "singleton_rate": round(sum(n == 1 for _, n, _ in conf_sets) / len(conf_sets), 4)}
    f1s = [r["f1"] for r in report["per_class_worst_first"]]
    report["in_dist_macro_f1"] = round(sum(f1s) / len(f1s), 4) if f1s else None
    for v in outcomes:
        for g in ("near_ood", "far_ood"):
            report["outcomes"][v].setdefault(g, mix(Counter()))
    report["unsafe_local_rate"] = {
        v: {g: report["outcomes"][v][g]["local"] for g in ("near_ood", "far_ood")} for v in outcomes}

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "cv_eval.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    (OUT / "cv_eval.md").write_text(to_md(report), encoding="utf-8")
    print(to_md(report))


def to_md(r: dict) -> str:
    L = [f"# CV + OOD eval\n\nModel: **{r['model']}** ({r['label_space_size']} labels). Images: {r['n_images']} "
         f"(in-dist {r['groups']['in_dist']}, near-OOD {r['groups']['near_ood']}, far-OOD {r['groups']['far_ood']}).\n",
         f"In-distribution accuracy **{r['in_dist_accuracy']}**, macro-F1 **{r['in_dist_macro_f1']}** "
         f"(n={r['in_dist_scored']} not rejected). Zone 1 pipeline p50 latency {r['pipeline_latency_ms_p50']} ms/image (CPU).\n",
         (f"Prediction sets ({'calibrated, target 90%' if r.get('conformal_in_dist', {}).get('calibrated') else 'UNcalibrated fallback'}): "
          f"coverage {r.get('conformal_in_dist', {}).get('empirical_coverage')}, mean size {r.get('conformal_in_dist', {}).get('mean_set_size')}, "
          f"singletons {r.get('conformal_in_dist', {}).get('singleton_rate')}.\n"),
         "## Outcome per group (share of images)\n",
         "| variant | group | reject | cloud (escalate) | local (answered offline) |", "|---|---|---|---|---|"]
    for v, groups in r["outcomes"].items():
        for g in ("in_dist", "near_ood", "far_ood"):
            m = groups.get(g, {})
            L.append(f"| {v} | {g} | {m.get('reject')} | {m.get('cloud')} | {m.get('local')} |")
    L += ["\n## OOD separability (AUROC, 0.5 = chance)\n", "| comparison | 1-top1 | 1-margin | entropy | 1-kNN sim (coverage gate) |", "|---|---|---|---|---|"]
    for k, v in r["ood_auroc"].items():
        L.append(f"| {k} | {v['1-top1']} | {v['1-margin']} | {v['entropy']} | {v['1-knn_sim']} |")
    L += ["\n## Worst in-distribution classes\n", "| class | precision | recall | F1 | n |", "|---|---|---|---|---|"]
    for row in r["per_class_worst_first"][:8]:
        L.append(f"| {row['class']} | {row['precision']} | {row['recall']} | {row['f1']} | {row['support']} |")
    if r["unsafe_local_examples"]:
        L += ["\n## Failure examples (OOD image answered offline)\n", "| image | group | true | predicted | top1 |", "|---|---|---|---|---|"]
        for f in r["unsafe_local_examples"]:
            L.append(f"| {Path(f['image']).name} | {f['group']} | {f['true']} | {f['predicted']} | {f['top1']} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
