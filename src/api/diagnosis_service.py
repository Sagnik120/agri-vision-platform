"""
Orchestrates one diagnosis exactly like the Streamlit shell does
(Zone 1 -> confidence gate -> optional Zone 2 escalation -> Zone 3 persistence),
but yields progress events so the web UI can show each real stage live.

Each saved diagnosis also gets a JSON sidecar + the uploaded photo under
var/uploads/, because the SQLite schema only keeps the summary fields.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterator
from pathlib import Path

from src.api.config import settings
from src.api.repository import get_history_item

_IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".webp")


def clean_label(label: str | None) -> str:
    if not label:
        return "Unknown"
    return " ".join(label.replace("___", " ").replace("_", " ").split()).strip() or "Unknown"


CLOUD_UNAVAILABLE_SUMMARY = ("The online advisor could not be reached, so this is the photo model's best guess. "
                             "Please confirm with your local KVK or agriculture officer.")
UNSURE_SUMMARY = ("The photo model is not sure what this is, and the online advisor could not be reached. "
                  "We will not guess.")
RETAKE_ACTION = "Take a clear, close photo of the affected leaf or body part in daylight and try again."
_UNKNOWN = {"", "unknown", "unclear", "uncertain", "undetermined", "insufficient_evidence", "n/a", "none"}


def _is_unknown(label: str | None) -> bool:
    return (label or "").strip().lower().replace(" ", "_") in _UNKNOWN


def _offline_advice(prediction: str | None, context: dict | None) -> dict:
    """Verified offline KB advice for the vision model's label (its sentences have hand-written Hindi)."""
    from src.zone1_edge.knowledge.local_advisory import get_advisory

    if _is_unknown(prediction):
        return {}
    adv = get_advisory(prediction, context)
    if adv.get("reference") == "Fallback":
        return {}
    return {k: adv.get(k) for k in ("summary", "actions", "warning", "safety_note", "context_note")}


def _jsonable(obj):
    """Round-trip through JSON so numpy scalars and other odd types become plain values."""
    return json.loads(json.dumps(obj, default=lambda o: float(o) if hasattr(o, "__float__") else str(o)))


def sidecar_path(observation_id: int) -> Path:
    return settings.upload_dir / f"{observation_id}.json"


_ANIMAL_TERMS = ("foot_and_mouth", "foot and mouth", "lumpy", "mastitis", "anthrax", "brucell", "bird flu", "avian",
                 "hemorrhagic", "haemorrhagic", "black quarter", "theileri", "babesi", "cattle", "buffalo",
                 "goat", "sheep", "poultry", "hoof", "udder")
_CROP_TERMS = ("tomato", "potato", "wheat", "maize", "corn", "rice", "paddy", "apple", "grape", "pepper", "peach",
               "cherry", "orange", "squash", "strawberry", "soybean", "blueberry", "raspberry", "cotton", "sugarcane",
               "blight", "leaf", "mildew", "mosaic", "rust", "scab", "septoria", "spider mite")


def domain_mismatch(domain: str | None, condition: str | None) -> bool:
    """True when the label belongs to the other domain, e.g. a crop photo 'diagnosed' with foot-and-mouth."""
    c = str(condition or "").lower().replace("___", " ")
    if domain == "crop":
        return any(t in c for t in _ANIMAL_TERMS)
    if domain == "livestock":
        return any(t in c for t in _CROP_TERMS)
    return False


def image_path_for(observation_id: int) -> Path | None:
    for ext in _IMAGE_EXTS:
        p = settings.upload_dir / f"{observation_id}{ext}"
        if p.exists():
            return p
    return None


def _stage(stage: str, status: str, **extra) -> dict:
    return {"type": "stage", "stage": stage, "status": status, **extra}


def run(
    farm_id: str,
    image_path: str,
    image_ext: str,
    domain: str,
    farmer_text: str,
    sensor_reading: dict | None,
    region: str | None,
    season: str | None,
) -> Iterator[dict]:
    # Heavy imports stay lazy so the API boots instantly and /health works without models.
    from src.zone1_edge.pipeline import build_cloud_payload_stub, run_zone1_pipeline
    from src.zone2_cloud import advisory_service
    from src.zone2_cloud.rag import retriever
    from src.zone3_memory.db import farm_memory

    yield _stage("vision", "active")
    result = run_zone1_pipeline(
        domain, image_path,
        farmer_text=farmer_text or None,
        sensor_reading=sensor_reading,
        mode=settings.expert_mode,
        region=region, season=season,
    )
    gate = result.get("gate", {})

    if gate.get("route") == "reject":
        yield _stage("vision", "error")
        yield {"type": "rejected", "reason": gate.get("reason") or "Please retake the photo."}
        return

    image_output = result.get("image_output") or {}
    actual_domain = image_output.get("domain", domain if domain in ("crop", "livestock") else "crop")
    yield _stage("vision", "done", domain=actual_domain, prediction=clean_label(gate.get("prediction")))

    route = gate.get("route", "local")
    yield _stage("gate", "done", route=route, confidence=gate.get("final_confidence", 0.0))

    obs_id = farm_memory.save_observation(
        farm_id=farm_id,
        domain=actual_domain,
        image_prediction=gate.get("prediction", "unknown"),
        visual_confidence=gate.get("visual_confidence", 0.0),
        farmer_text=farmer_text or "",
        sensor_json=json.dumps(result.get("sensor_output") or {}),
        route=route,
    )

    extra: dict = {}
    if route == "local":
        adv = result.get("local_advisory") or {}
        condition, certainty = gate.get("prediction", "Unknown"), "possible"
        source = "local_offline"
    else:
        yield _stage("knowledge", "active")
        from src.zone2_cloud import guardrails
        query = f"{clean_label(gate.get('prediction', ''))} {farmer_text or ''}"
        docs = retriever.retrieve_docs(query, k=3)
        retrieval = guardrails.assess_retrieval(docs)
        rag_knowledge = retriever.format_docs(docs) if docs else ""
        farm_hist = farm_memory.format_farm_history(farm_memory.get_farm_history_records(farm_id))
        yield _stage("knowledge", "done")

        yield _stage("cloud", "active")
        payload = build_cloud_payload_stub(result)
        payload.update(farmer_text=farmer_text or "", farm_history=farm_hist,
                       retrieved_knowledge=rag_knowledge, image_path=image_path, _retrieval=retrieval)
        cloud = advisory_service.generate_advisory(payload)
        yield _stage("cloud", "done")

        diag, adv = cloud.get("diagnosis", {}) or {}, cloud.get("advisory", {}) or {}
        condition, certainty = diag.get("condition", "Unknown"), diag.get("certainty", "possible")
        if "MOCK-client" in str(cloud.get("_backend")):
            # No real cloud model configured (free/offline demo): never show the mock's placeholder diagnosis.
            # Treat it exactly like "cloud unavailable" so the farmer gets the vision guess + verified KB advice.
            condition, adv = "unknown", {"summary": "Error generating advisory.", "actions": [], "warning": ""}
        source = "cloud_gemini"  # DB CHECK constraint; the real backend is in detail["advisory_backend"]
        kb_advice = _offline_advice(gate.get("prediction"), result.get("context"))
        cloud_fallback = False
        unc = result.get("uncertainty") or {}
        if _is_unknown(condition) and unc.get("ood_suspect"):
            # Cloud could not help AND the photo model itself does not recognise the image:
            # say so plainly instead of showing a low-confidence guess as a diagnosis.
            condition, certainty, cloud_fallback = "Unknown", "insufficient_evidence", True
            adv = {"summary": UNSURE_SUMMARY, "actions": [RETAKE_ACTION, "Show it to your local KVK or veterinary officer."],
                   "warning": ""}
        elif _is_unknown(condition) and not _is_unknown(gate.get("prediction")):
            # The cloud advisor failed or would not commit: keep the vision model's best guess
            # (at its own, lower confidence) instead of showing "Unknown" to the farmer.
            condition, certainty = gate.get("prediction"), "possible"
            cloud_fallback = True
            if kb_advice and (adv.get("summary", "").startswith("Error") or not adv.get("summary")):
                adv = {**adv, **{k: v for k, v in kb_advice.items() if v}}
            elif (adv.get("summary") or "").startswith("Error"):
                adv = {**adv, "summary": CLOUD_UNAVAILABLE_SUMMARY}
        extra = {
            "expert_consultation_recommended": bool(cloud.get("expert_consultation_recommended")),
            "citations": cloud.get("cited_knowledge") or [],
            "citation_check": cloud.get("_citation_check") or {},
            "weather": cloud.get("_weather_used"),
            "advisory_backend": cloud.get("_backend"),
            "cloud_fallback": cloud_fallback,
            # Offline KB advice for the same label: lets the Hindi voice speak verified, hand-translated
            # advice when the English cloud advice can't be machine-translated.
            "kb_advice": kb_advice or None,
            "guardrails": (cloud.get("_guardrails") or {}).get("fired", []),
            "retrieval": {k: retrieval.get(k) for k in ("supported", "top_score", "backend", "n_docs")},
            "cloud_latency_ms": cloud.get("_latency_ms"),
        }

    # Never a crop record with an animal disease (or the reverse): that is a routing/LLM slip, not a diagnosis.
    if domain_mismatch(actual_domain, condition):
        condition, certainty = "Unknown", "insufficient_evidence"
        adv = {"summary": UNSURE_SUMMARY, "actions": [RETAKE_ACTION, "Show it to your local KVK or veterinary officer."],
               "warning": ""}

    # Notifiable animal disease (FMD, lumpy skin, bird flu…): raise an admin safety alert for the region.
    from src.zone2_cloud.guardrails import _is_reportable
    if _is_reportable(str(condition)) or _is_reportable(str(gate.get("prediction", ""))):
        from src.saathi import safety
        safety.log_event(source="diagnosis", category="notifiable_disease", severity="high",
                         excerpt=clean_label(condition if not _is_unknown(condition) else gate.get("prediction")),
                         action="vet escalation advised", farm_id=farm_id, region=region)
    diag_id = farm_memory.save_diagnosis(obs_id, condition=condition, certainty=certainty,
                                         final_confidence=gate.get("final_confidence", 0.0))
    farm_memory.save_advisory(diag_id, source=source, summary=adv.get("summary", ""),
                              actions=adv.get("actions", []), warning=adv.get("warning", ""))

    expl = result.get("explainability") or {}
    ctx = result.get("context") or {}
    detail = {
        "id": obs_id,
        "domain": actual_domain,
        "route": route,
        "prediction": gate.get("prediction"),
        "condition": clean_label(condition),
        "certainty": certainty,
        "confidence": gate.get("final_confidence", 0.0),
        "visual_confidence": gate.get("visual_confidence", 0.0),
        "evidence_agreement": gate.get("evidence_agreement"),
        "summary": adv.get("summary", ""),
        "actions": [a for a in adv.get("actions", []) if a],
        "warning": adv.get("warning", ""),
        "safety_note": adv.get("safety_note", ""),
        "top_predictions": [
            {"label": clean_label(v.get("label")), "confidence": v.get("confidence", 0.0)}
            for _, v in sorted(expl.get("top3", {}).items())
        ],
        "reason": expl.get("reason_string", ""),
        "context": {"season": ctx.get("season"), "region": ctx.get("region"), "note": adv.get("context_note")},
        "quality_flag": (result.get("quality") or {}).get("quality_flag", "ok"),
        "vision_backend": image_output.get("_backend", "unknown"),
        "moe": image_output.get("_moe"),
        "uncertainty": {k: (result.get("uncertainty") or {}).get(k)
                        for k in ("ood_suspect", "top1", "margin", "norm_entropy", "prediction_set")},
        "farmer_text": farmer_text or "",
        "sensor": result.get("sensor_output"),
        "expert_consultation_recommended": False,
        "citations": [],
        **extra,
    }
    detail = _jsonable(detail)

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    for old in _IMAGE_EXTS:  # a leftover photo with the same id (another database) must never show for this record
        (settings.upload_dir / f"{obs_id}{old}").unlink(missing_ok=True)
    shutil.copyfile(image_path, settings.upload_dir / f"{obs_id}{image_ext}")
    sidecar_path(obs_id).write_text(json.dumps(detail, ensure_ascii=False, indent=2))

    yield {"type": "result", "data": load_detail(farm_id, obs_id)}


def load_detail(farm_id: str, observation_id: int) -> dict | None:
    row = get_history_item(farm_id, observation_id)
    if not row:
        return None
    side = sidecar_path(observation_id)
    if side.exists():
        detail = json.loads(side.read_text())
    else:
        # Records created before the API existed (e.g. via Streamlit) have no sidecar.
        detail = {
            "id": observation_id, "domain": row["domain"], "route": row["route"],
            "prediction": row["image_prediction"], "condition": clean_label(row["condition"]),
            "certainty": row["certainty"], "confidence": row["final_confidence"] or 0.0,
            "visual_confidence": row["visual_confidence"] or 0.0, "summary": row["summary"] or "",
            "actions": json.loads(row.get("actions_json") or "[]"), "warning": row.get("warning") or "",
            "top_predictions": [], "citations": [],
            "farmer_text": row["farmer_text"] or "", "context": {},
        }
    detail["created_at"] = row["created_at"]
    detail["has_image"] = image_path_for(observation_id) is not None
    return detail
