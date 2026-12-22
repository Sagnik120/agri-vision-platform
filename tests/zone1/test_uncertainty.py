"""OOD suspicion, split-conformal sets, and the pipeline's fail-safe paths."""

import random

import pytest

from src.zone1_edge.multimodal import confidence_gate, uncertainty
from src.zone1_edge.pipeline import run_zone1_pipeline


def test_confident_distribution_is_not_ood():
    r = uncertainty.ood_check([["tomato_late_blight", 0.92], ["tomato_early_blight", 0.05], ["healthy", 0.03]])
    assert r["ood_suspect"] is False and r["margin"] > 0.8


def test_flat_distribution_is_ood():
    r = uncertainty.ood_check([["a", 0.26], ["b", 0.25], ["c", 0.25], ["d", 0.24]])
    assert r["ood_suspect"] is True and r["norm_entropy"] > 0.99


def test_low_top1_is_ood_even_with_margin():
    assert uncertainty.ood_check([["a", 0.35], ["b", 0.10], ["c", 0.05]])["ood_suspect"] is True


def test_empty_topk_is_ood():
    assert uncertainty.ood_check([])["ood_suspect"] is True


def test_calibrate_lac_finite_sample_quantile():
    # scores = 1 - p = 0.0 .. 0.9 ; n=10, alpha=0.1 -> rank ceil(11*0.9)=10 -> largest score
    assert uncertainty.calibrate_lac([1.0 - i / 10 for i in range(10)], alpha=0.1) == pytest.approx(0.9)
    assert uncertainty.calibrate_lac([0.9, 0.8], alpha=0.1) == 1.0  # too few points -> include everything


def test_conformal_coverage_guarantee_holds_on_synthetic_data():
    """Statistical check of the implementation (not a claim about our model): >= 1-alpha coverage."""
    rng = random.Random(0)
    labels = [f"c{i}" for i in range(6)]

    def sample():
        true = rng.randrange(6)
        logits = [rng.gauss(0, 1) + (2.0 if i == true else 0.0) for i in range(6)]
        z = sum(2.718281828 ** v for v in logits)
        probs = [2.718281828 ** v / z for v in logits]
        top_k = sorted(zip(labels, probs), key=lambda t: t[1], reverse=True)
        return labels[true], probs[true], [list(t) for t in top_k]

    cal = [sample() for _ in range(2000)]
    qhat = uncertainty.calibrate_lac([p for _, p, _ in cal], alpha=0.1)
    test = [sample() for _ in range(3000)]
    covered = sum(true in uncertainty.lac_set(tk, qhat) for true, _, tk in test) / len(test)
    assert covered >= 0.88  # 0.90 target, small slack for sampling noise
    sizes = [len(uncertainty.lac_set(tk, qhat)) for _, _, tk in test]
    assert 1 <= sum(sizes) / len(sizes) < 6  # informative: smaller than "all labels"


def test_prediction_set_uncalibrated_fallback_is_labelled(monkeypatch):
    monkeypatch.setattr(uncertainty, "_load_conformal", lambda: {})
    ps = uncertainty.prediction_set([["a", 0.6], ["b", 0.35], ["c", 0.05]], "crop")
    assert ps["calibrated"] is False and ps["labels"] == ["a", "b"]


def test_prediction_set_uses_calibrated_qhat(monkeypatch):
    monkeypatch.setattr(uncertainty, "_load_conformal", lambda: {"crop": {"qhat": 0.7, "alpha": 0.1}})
    ps = uncertainty.prediction_set([["a", 0.6], ["b", 0.35], ["c", 0.05]], "crop")
    assert ps["calibrated"] is True and ps["labels"] == ["a", "b"] and ps["coverage_target"] == 0.9


def test_gate_never_routes_ood_locally():
    fusion = {"prediction": "tomato_early_blight", "visual_confidence": 0.95, "final_confidence": 0.95,
              "evidence_agreement": "high", "text_support": True}
    assert confidence_gate.decide_route(fusion)["route"] == "local"
    g = confidence_gate.decide_route(fusion, ood_suspect=True)
    assert g["route"] == "cloud" and g["advisory_tier"] == "refer_expert"
    assert any("out-of-distribution" in r for r in g["threshold_reason"])


def test_pipeline_rejects_unreadable_file(tmp_path):
    bad = tmp_path / "leaf.jpg"
    bad.write_bytes(b"this is not an image")
    r = run_zone1_pipeline("crop", str(bad), mode="mock")
    assert r["gate"]["route"] == "reject" and "could not be read" in r["gate"]["reason"]


def test_pipeline_rejects_missing_file(tmp_path):
    r = run_zone1_pipeline("crop", str(tmp_path / "nope.jpg"), mode="mock")
    assert r["gate"]["route"] == "reject"


def test_pipeline_attaches_uncertainty(synthetic_crop_image):
    r = run_zone1_pipeline("crop", synthetic_crop_image, mode="mock")
    assert "uncertainty" in r and "prediction_set" in r["uncertainty"]
    assert r["gate"]["_debug_gate"]["ood_suspect"] == r["uncertainty"]["ood_suspect"]
