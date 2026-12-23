"""Coverage gate helpers, the revised quality gate, and the cloud-down + OOD 'will not guess' path."""

import numpy as np
import pytest

from src.zone1_edge.multimodal import coverage_gate
from src.zone1_edge.quality.quality_check import compute_quality


@pytest.mark.parametrize("raw,species", [
    ("Corn_(maize)___Common_rust_", "maize"), ("Corn___Common_Rust", "maize"), ("Apple___healthy", "apple"),
    ("Pepper,_bell___Bacterial_spot", "pepper"), ("Orange___Haunglongbing_(Citrus_greening)", "citrus"),
    ("Potato___Late_Blight", "potato"), ("Cherry_(including_sour)___healthy", "cherry"),
])
def test_species_of_does_not_merge_healthy_classes(raw, species):
    assert coverage_gate.species_of(raw) == species


def test_knn_similarity_picks_nearest():
    bank = np.eye(4, dtype=np.float32)
    q = np.array([0.0, 0.8, 0.6, 0.0], dtype=np.float32)
    sim, idx = coverage_gate.knn_similarity(q, bank, k=1)
    assert idx == 1 and sim == pytest.approx(0.8)
    sim2, _ = coverage_gate.knn_similarity(q, bank, k=2)
    assert sim2 == pytest.approx(0.7)


def test_check_reports_unavailable_without_bank(monkeypatch, tmp_path):
    monkeypatch.setattr(coverage_gate, "bank_path", lambda d: tmp_path / "missing.npz")
    coverage_gate._load_bank.cache_clear()
    try:
        assert coverage_gate.check("x.jpg")["available"] is False
    finally:
        coverage_gate._load_bank.cache_clear()


def _leaf_on_dark_background():
    rng = np.random.default_rng(0)
    img = np.zeros((256, 256, 3), np.uint8)  # 60% black background, like PlantVillage maize photos
    leaf = rng.integers(60, 200, (160, 256, 3), dtype=np.uint8)
    img[48:208] = leaf
    return img


def test_dark_background_leaf_is_not_rejected():
    """Regression: the old 'share of near-black pixels' rule rejected leaves shot on dark cloth/soil."""
    q = compute_quality(_leaf_on_dark_background())
    assert q["quality_flag"] != "reject", q


def test_underexposed_photo_is_rejected():
    img = (_leaf_on_dark_background().astype(np.float32) * 0.12).astype(np.uint8)
    assert compute_quality(img)["quality_flag"] == "reject"


def test_motion_blur_is_at_least_warned():
    import cv2
    rng = np.random.default_rng(1)
    img = rng.integers(0, 255, (256, 256, 3), dtype=np.uint8)
    img = cv2.GaussianBlur(img, (0, 0), 1.0)
    k = np.zeros((25, 25), np.float32)
    k[12, :] = 1 / 25
    q = compute_quality(cv2.filter2D(img, -1, k))
    assert q["quality_flag"] in ("warn", "reject")
    assert q["metrics"]["anisotropy"] < 0.25


def test_cloud_down_and_ood_does_not_guess(monkeypatch, tmp_path):
    import dataclasses

    import src.zone1_edge.pipeline as pipeline
    import src.zone2_cloud.advisory_service as advisory_service
    from src.api import config, diagnosis_service
    from src.zone3_memory.db import farm_memory

    monkeypatch.setattr(farm_memory, "DEFAULT_DB_PATH", tmp_path / "farm.db")
    farm_memory.init_db()
    monkeypatch.setattr(diagnosis_service, "settings",
                        dataclasses.replace(config.settings, upload_dir=tmp_path / "uploads"))
    gate = {"route": "cloud", "prediction": "Potato___Early_Blight", "visual_confidence": 0.93, "final_confidence": 0.93}
    monkeypatch.setattr(pipeline, "run_zone1_pipeline", lambda *a, **k: {
        "gate": gate, "image_output": {"domain": "crop"}, "context": {},
        "uncertainty": {"ood_suspect": True, "top1": 0.93, "prediction_set": {"labels": ["x"], "size": 1}}})
    monkeypatch.setattr(pipeline, "build_cloud_payload_stub", lambda r: {})
    monkeypatch.setattr(advisory_service, "generate_advisory", lambda p: dict(advisory_service.SAFE_FALLBACK))
    img = tmp_path / "leaf.jpg"
    img.write_bytes(b"x")
    events = list(diagnosis_service.run("FARM-001", str(img), ".jpg", "crop", "", None, None, None))
    d = next(e["data"] for e in events if e["type"] == "result")
    assert d["condition"] == "Unknown" and d["certainty"] == "insufficient_evidence"
    assert d["summary"] == diagnosis_service.UNSURE_SUMMARY
    assert d["uncertainty"]["ood_suspect"] is True
