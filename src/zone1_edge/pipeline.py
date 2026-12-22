"""
pipeline.py — Person A, Zone 1. THE end-to-end orchestrator.

Wires together, in order:
  1. task_router.route()              -> image expert output   (instructions/contract.md #1)
  2. multimodal.text_evidence.run()   -> text evidence output   (instructions/contract.md #3)
  3. multimodal.sensor_expert.run()   -> sensor output           (instructions/contract.md #4)  [livestock only, optional]
  4. multimodal.fusion.fuse()         -> fusion output           (instructions/contract.md #5)
  5. multimodal.confidence_gate.decide_route() -> final route + gate debug info
  6. knowledge.local_advisory.get_advisory()   -> ONLY if route == 'local'

This is exactly "Person A's whole pipeline" referenced in the plan
(Hour 6:45-7:30: "Wire Person A's whole pipeline into Streamlit tabs").
Person B's UI/cloud code calls `run_zone1_pipeline(...)` and branches on
`result["gate"]["route"]`.

Run the built-in self-test:
    python -m src.zone1_edge.pipeline --selftest
"""

from __future__ import annotations

import argparse
import json
from typing import Optional

from src.zone1_edge.task_router import task_router
from src.zone1_edge.multimodal import text_evidence, sensor_expert, fusion, confidence_gate
from src.zone1_edge import config
from src.zone1_edge.knowledge import local_advisory


def coverage_enabled() -> bool:
    import os
    return os.environ.get("AGRIVISION_COVERAGE_GATE", "auto").lower() not in ("0", "false", "off")


def run_zone1_pipeline(
    domain: str,
    image_path: str,
    farmer_text: Optional[str] = None,
    sensor_reading: Optional[dict] = None,
    input_quality_ok: bool = True,
    mode: str = None,
    region: Optional[str] = None,
    season: Optional[str] = None,
) -> dict:
    """
    domain: "crop" | "livestock" | "auto"
    region/season: optional farm context. Used ONLY for advisory text and the
    cloud payload — never for the visual prediction or the moe_gate.
    """
    import cv2
    from src.zone1_edge.quality import quality_check
    
    # 1. Quality Check
    img = cv2.imread(image_path)
    if img is None:
        # Unreadable / corrupt / non-image file. Previously this fell through as quality "ok" and the
        # model was asked to classify garbage. Fail safe: never diagnose what we could not decode.
        return {
            "gate": {"route": "reject", "reason": "The photo could not be read. Please take the photo again."},
            "quality": {"quality_flag": "reject", "reasons": ["unreadable image"]},
        }
    quality_res = quality_check.compute_quality(img)
    if quality_res["quality_flag"] == "reject":
        reason_str = " ".join(quality_res.get("reasons", ["Image too blurry or dark. Please retake the photo."]))
        return {
            "gate": {"route": "reject", "reason": reason_str},
            "quality": quality_res
        }
    input_quality_ok = input_quality_ok and (quality_res["quality_flag"] == "ok")

    # 2. Task Routing
    if domain == "auto":
        router_res = task_router.auto_route(image_path, mode=mode)
        actual_domain = router_res["chosen_domain"]
        image_output = router_res["expert_output"]
    else:
        actual_domain = domain
        image_output = task_router.route(actual_domain, image_path, mode=mode)

    if actual_domain == "none":
        return {
            "gate": {"route": "reject", "reason": "This image doesn't appear to be a crop or livestock photo — please retake or upload a relevant photo."},
            "quality": {"quality_flag": "ok"}
        }

    text_ev = None
    if farmer_text:
        text_ev = text_evidence.run({"text": farmer_text, "language": "hi", "confidence": None})

    sensor_out = None
    if actual_domain == "livestock" and sensor_reading is not None:
        sensor_out = sensor_expert.run(
            temperature=sensor_reading.get("temperature"),
            activity=sensor_reading.get("activity"),
            feed_intake=sensor_reading.get("feed_intake"),
            previous_reading=sensor_reading.get("previous_reading"),
        )

    # Uncertainty on the *visual* distribution (before text/sensor fusion can inflate it).
    from src.zone1_edge.multimodal import uncertainty
    unc = uncertainty.assess(image_output.get("top_k", []), actual_domain)
    # Coverage gate: is this a plant the expert was trained on at all? (kNN in CLIP space; see coverage_gate.py)
    if actual_domain == "crop" and (mode or config.EXPERT_MODE) != "mock" and coverage_enabled():
        from src.zone1_edge.multimodal import coverage_gate
        cov = coverage_gate.check(image_path, "crop", top1=unc.get("top1"))
        unc["coverage"] = cov
        if cov.get("available") and not cov.get("covered"):
            unc["ood_suspect"] = True
            unc["reasons"] = unc.get("reasons", []) + [cov.get("reason") or "not covered by the offline model"]

    fusion_out = fusion.fuse(image_output, text_ev, sensor_out)
    gate_out = confidence_gate.decide_route(fusion_out, input_quality_ok=input_quality_ok,
                                            ood_suspect=unc["ood_suspect"])

    # 5. Explainability
    from src.zone1_edge.explainability import explainability
    explain_top3 = explainability.format_top3(image_output.get("top_k", []))
    explain_reason = explainability.format_reason(
        gate_out.get("threshold_reason", []), 
        gate_out.get("advisory_tier", "local")
    )
    explain_out = {
        "top3": explain_top3,
        "reason_string": explain_reason
    }

    from src.zone1_edge.context.farm_context import build_context
    context = build_context(region, season)

    local_adv = None
    if gate_out["route"] == "local":
        local_adv = local_advisory.get_advisory(gate_out["prediction"], context=context)

    return {
        "image_output": image_output,
        "text_evidence": text_ev,
        "sensor_output": sensor_out,
        "fusion": fusion_out,
        "gate": gate_out,
        "explainability": explain_out,
        "local_advisory": local_adv,
        "context": context,
        "uncertainty": unc,
        "quality": quality_res,
    }


def build_cloud_payload_stub(pipeline_result: dict, farm_history: str = "",
                              retrieved_knowledge: str = "") -> dict:
    """
    Convenience helper matching instructions/contract.md #6 shape, so Person B can see
    exactly what Zone 1 hands over when route == 'cloud'. Person B's real
    gemini_client.py will build this for real (with actual RAG retrieval +
    farm history from SQLite) — this stub just proves the shape is correct.
    """
    gate = pipeline_result.get("gate", {})
    text_ev = pipeline_result.get("text_evidence") or {"symptoms": []}
    sensor_out = pipeline_result.get("sensor_output")
    image_output = pipeline_result.get("image_output", {"domain": "unknown"})
    return {
        "domain": image_output["domain"],
        "image_prediction": gate["prediction"],
        "visual_confidence": gate["visual_confidence"],
        "farmer_text": "",  # Person B fills raw farmer text here
        "text_evidence": text_ev.get("symptoms", []),
        "sensor_data": sensor_out,
        "farm_history": farm_history,
        "retrieved_knowledge": retrieved_knowledge,
        # Additive keys appended at the END (contract.md allows trailing extras).
        # Zone 2 fills `weather` cloud-side; Zone 1 never calls the network.
        "region": (pipeline_result.get("context") or {}).get("region"),
        "season": (pipeline_result.get("context") or {}).get("season"),
        "weather": None,
    }


def _selftest():
    """Runs a few synthetic scenarios through the whole pipeline, offline."""
    import os
    from PIL import Image

    tmp_dir = "/tmp/agrivision_selftest"
    os.makedirs(tmp_dir, exist_ok=True)
    crop_img = os.path.join(tmp_dir, "crop.jpg")
    livestock_img = os.path.join(tmp_dir, "livestock.jpg")
    import numpy as np

    def create_noisy_image(base_color, size=(64, 64)):
        arr = np.random.normal(loc=base_color, scale=30, size=(size[0], size[1], 3))
        arr = np.clip(arr, 0, 255).astype(np.uint8)
        return Image.fromarray(arr)

    create_noisy_image((120, 200, 80)).save(crop_img)
    create_noisy_image((200, 150, 100)).save(livestock_img)

    print("=" * 70)
    print("SCENARIO 1: Crop, with supporting Hindi text -> expect route=local")
    r1 = run_zone1_pipeline("crop", crop_img,
                              farmer_text="पत्तियों पर भूरे धब्बे और पीली पत्तियां हैं",
                              mode="mock")
    print(json.dumps(r1, indent=2, ensure_ascii=False))

    print("=" * 70)
    print("SCENARIO 2: Livestock, with anomalous sensor -> may escalate to cloud")
    r2 = run_zone1_pipeline("livestock", livestock_img,
                              farmer_text="गाय को बुखार है और लंगड़ा रही है",
                              sensor_reading={"temperature": 40.5, "activity": "low",
                                              "feed_intake": "very_low"},
                              mode="mock")
    print(json.dumps(r2, indent=2, ensure_ascii=False))

    print("=" * 70)
    print("SCENARIO 3: Crop, no text/sensor at all (image-only) -> ambiguous evidence")
    r3 = run_zone1_pipeline("crop", crop_img, mode="mock")
    print(json.dumps(r3, indent=2, ensure_ascii=False))

    print("=" * 70)
    print("SELFTEST PASSED: all 3 scenarios ran end-to-end with no exceptions.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--selftest", action="store_true")
    p.add_argument("--domain", choices=["crop", "livestock"])
    p.add_argument("--image", type=str)
    p.add_argument("--text", type=str, default=None)
    args = p.parse_args()

    if args.selftest:
        _selftest()
    elif args.domain and args.image:
        result = run_zone1_pipeline(args.domain, args.image, farmer_text=args.text)
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        p.print_help()
