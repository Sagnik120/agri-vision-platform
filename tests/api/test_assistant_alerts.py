"""Voice assistant + regional alerts API. No network, no LLM: TTS, retrieval and translation are faked."""

import asyncio
import os
from src.zone3_memory.db import engine

os.environ["TRANSLATION_ENABLED"] = "false"  # never download IndicTrans2 in tests
os.environ["GEMINI_ENABLED"] = "false"

import pytest
from fastapi.testclient import TestClient

from src.api import voice
from src.api.main import app
from src.api.security import issue_token
from src.zone3_memory.db import farm_memory


@pytest.fixture(autouse=True)
def tmp_tts_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(voice, "TTS_CACHE_DIR", tmp_path / "tts")


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db = tmp_path / "farm.db"
    monkeypatch.setattr(farm_memory, "DEFAULT_DB_PATH", db)
    farm_memory.init_db()
    with engine.connect() as conn:
        for fid, region in [("F1", "Punjab"), ("F2", "Punjab"), ("F3", "Punjab"), ("F4", "Kerala")]:
            conn.execute("INSERT INTO farm (farm_id, phone, farmer_name, location) VALUES (?,?,?,?)",
                         (fid, f"98765000{fid[-1]}0", f"Farmer {fid}", region))
    return TestClient(app)


def auth(fid="F1"):
    return {"Authorization": f"Bearer {issue_token({'typ': 'session', 'sub': fid})}"}


def admin_auth():
    return {"Authorization": f"Bearer {issue_token({'typ': 'admin', 'sub': 'admin'})}"}


def add_case(fid, label, domain="crop"):
    oid = farm_memory.save_observation(fid, domain, label, 0.9, "", "{}", "local")
    farm_memory.save_diagnosis(oid, label, "possible", 0.9)


# --- alerts -----------------------------------------------------------------

def test_outbreak_alert_from_neighbouring_farms(client):
    for fid in ("F1", "F2", "F3"):
        add_case(fid, "Potato___Late_blight")
    add_case("F4", "Potato___Late_blight")  # other region: must not count
    add_case("F2", "Tomato___healthy")      # healthy never alerts

    body = client.get("/api/v1/alerts", headers=auth("F1")).json()
    assert body["region"] == "Punjab"
    [a] = [a for a in body["alerts"] if a["source"] == "outbreak"]
    assert a["farms"] == 3 and a["cases"] == 3 and a["severity"] == "high"
    assert a["precautions"], "precautions must come from the offline KB"
    assert all("healthy" not in x["condition"].lower() for x in body["alerts"])


def test_single_farm_repeats_are_low_severity(client):
    add_case("F1", "Tomato___Early_blight")
    body = client.get("/api/v1/alerts", headers=auth("F1")).json()
    [a] = body["alerts"]
    assert a["severity"] == "low" and a["farms"] == 1
    assert a["own_farm_only"] is True
    other = client.get("/api/v1/alerts", headers=auth("F2")).json()["alerts"][0]
    assert other["own_farm_only"] is False


def test_seasonal_watchlist_always_present(client):
    body = client.get("/api/v1/alerts", headers=auth("F4")).json()
    assert body["season"] in ("kharif", "rabi", "zaid")
    assert body["seasonal"] and all(s["precautions"] for s in body["seasonal"])


def test_admin_broadcast_targets_region(client):
    h = admin_auth()
    r = client.post("/api/v1/admin/alerts", headers=h, json={
        "region": "Punjab", "severity": "high", "title": "LSD cases", "message": "Vaccinate cattle.",
        "title_hi": "लम्पी रोग", "message_hi": "पशुओं का टीकाकरण कराएं।"})
    assert r.status_code == 201
    aid = r.json()["id"]
    client.post("/api/v1/admin/alerts", headers=h, json={"title": "All India", "message": "Heat wave."})

    punjab = [a["title"] for a in client.get("/api/v1/alerts", headers=auth("F1")).json()["alerts"]]
    kerala = [a["title"] for a in client.get("/api/v1/alerts", headers=auth("F4")).json()["alerts"]]
    assert "LSD cases" in punjab and "All India" in punjab
    assert "LSD cases" not in kerala and "All India" in kerala

    assert client.delete(f"/api/v1/admin/alerts/{aid}", headers=h).status_code == 204
    assert client.delete(f"/api/v1/admin/alerts/{aid}", headers=h).status_code == 404


def test_admin_alert_validation_and_auth(client):
    assert client.post("/api/v1/admin/alerts", headers=auth(), json={"title": "x", "message": "y"}).status_code == 401
    bad = client.post("/api/v1/admin/alerts", headers=admin_auth(), json={"region": "Atlantis", "title": "x", "message": "y"})
    assert bad.status_code == 422
    assert client.get("/api/v1/alerts").status_code == 401


# --- voice ------------------------------------------------------------------

class FakeCommunicate:
    calls = 0

    def __init__(self, text, voice_name, rate=None):
        self.voice = voice_name

    async def stream(self):
        FakeCommunicate.calls += 1
        yield {"type": "WordBoundary"}
        yield {"type": "audio", "data": b"ID3fake-" + self.voice.encode()}


def test_synthesize_picks_hindi_voice_and_caches():
    FakeCommunicate.calls = 0
    audio = asyncio.run(voice.synthesize("नमस्ते किसान भाई", communicate_cls=FakeCommunicate))
    assert audio.endswith(b"hi-IN-SwaraNeural")
    asyncio.run(voice.synthesize("नमस्ते किसान भाई", communicate_cls=FakeCommunicate))
    assert FakeCommunicate.calls == 1  # second call served from disk cache


def test_synthesize_english_and_cleanup():
    audio = asyncio.run(voice.synthesize("**Spray** in the morning [KB-001]", "en", communicate_cls=FakeCommunicate))
    assert audio.endswith(b"en-IN-NeerjaNeural")
    assert voice.clean_for_speech("**Spray** [KB-001] now") == "Spray now"


def test_tts_endpoint_503_when_engine_missing(client, monkeypatch):
    monkeypatch.setattr(voice, "tts_available", lambda: False)
    r = client.post("/api/v1/voice/tts", headers=auth(), json={"text": "hello", "lang": "en"})
    assert r.status_code == 503  # frontend falls back to the browser voice
    assert client.post("/api/v1/voice/tts", json={"text": "hello"}).status_code == 401


def test_detect_lang():
    assert voice.detect_lang("पत्तियों पर धब्बे हैं") == "hi"
    assert voice.detect_lang("spots on leaves") == "en"


# --- follow-up questions ----------------------------------------------------

DOCS = [{"doc_id": "KB-LATE", "text": "# Late blight\n\n**Description:** Late blight spreads fast in cool wet weather.\n\n**Safety Critical:** True\n\n## Actions\n- Remove infected plants.\n- Avoid overhead irrigation.\n- Extra step.\n"}]


def test_answer_without_llm_uses_knowledge_base():
    out = voice.answer_question("how to stop blight", "en", retrieve=lambda q, k: DOCS)
    assert out["backend"] == "knowledge_base"
    assert out["answer"] == ("Late blight spreads fast in cool wet weather. "
                             "What you can do: Remove infected plants. Avoid overhead irrigation.")
    assert out["sources"] == ["KB-LATE"]


def test_answer_with_injected_llm_strips_doses_and_translates():
    out = voice.answer_question(
        "dawai kitni?", "hi", context={"condition": "Late blight"},
        llm=lambda q, d, c: "Use 2 g/L of fungicide and ask your KVK.",
        retrieve=lambda q, k: DOCS, translate=lambda xs: [f"HI:{x}" for x in xs],
    )
    assert out["backend"] == "gemini" and out["translated"] and out["lang"] == "hi"
    assert "2 g/L" not in out["answer_en"]


def test_answer_hindi_without_translator_returns_english():
    out = voice.answer_question("blight?", "hi", retrieve=lambda q, k: DOCS, translate=lambda xs: None)
    assert out["lang"] == "en" and not out["translated"]


def test_llm_failure_falls_back(monkeypatch):
    def boom(*a):
        raise RuntimeError("quota")
    out = voice.answer_question("blight?", "en", llm=boom, retrieve=lambda q, k: DOCS)
    assert out["backend"] == "knowledge_base"


def test_ask_endpoint(client, monkeypatch):
    import src.zone2_cloud.rag.retriever as retriever

    monkeypatch.setattr(retriever, "retrieve_docs", lambda q, k=3, **kw: DOCS)
    monkeypatch.setattr(voice, "_gemini_ready", lambda: False)
    r = client.post("/api/v1/assistant/ask", headers=auth(), json={"question": "what is late blight", "lang": "en"})
    assert r.status_code == 200 and r.json()["backend"] == "knowledge_base"


def test_meta_and_voice_status(client):
    assert "neural_voice" in client.get("/api/v1/meta").json()
    assert set(client.get("/api/v1/voice/status").json()) >= {"tts", "voices", "llm"}


# --- cloud advisor failure: keep the vision model's guess -------------------

def _run_cloud(monkeypatch, tmp_path, cloud_result):
    import src.zone1_edge.pipeline as pipeline
    import src.zone2_cloud.advisory_service as advisory_service
    import src.zone2_cloud.rag.retriever as retriever
    from src.api import config, diagnosis_service

    import dataclasses

    # settings is a frozen dataclass: give diagnosis_service a patched copy (restored after the test).
    monkeypatch.setattr(diagnosis_service, "settings", dataclasses.replace(config.settings, upload_dir=tmp_path / "uploads"))
    gate = {"route": "cloud", "prediction": "Potato___Late_blight", "visual_confidence": 0.41, "final_confidence": 0.41}
    monkeypatch.setattr(pipeline, "run_zone1_pipeline", lambda *a, **k: {
        "gate": gate, "image_output": {"domain": "crop"}, "context": {"season": "rabi", "region": "Punjab"}})
    monkeypatch.setattr(pipeline, "build_cloud_payload_stub", lambda r: {})
    monkeypatch.setattr(retriever, "retrieve", lambda q, k=3: "")
    monkeypatch.setattr(advisory_service, "generate_advisory", lambda p: cloud_result)
    img = tmp_path / "leaf.jpg"
    img.write_bytes(b"x")
    events = list(diagnosis_service.run("F1", str(img), ".jpg", "crop", "", None, "Punjab", None))
    return next(e["data"] for e in events if e["type"] == "result")


def test_cloud_failure_keeps_vision_guess_and_offline_advice(client, monkeypatch, tmp_path):
    from src.zone2_cloud.advisory_service import SAFE_FALLBACK

    d = _run_cloud(monkeypatch, tmp_path, dict(SAFE_FALLBACK))
    assert d["condition"] == "Potato Late blight" and d["certainty"] == "possible"
    assert d["cloud_fallback"] is True
    assert not d["summary"].startswith("Error")
    assert d["kb_advice"] and d["kb_advice"]["actions"]


def test_cloud_success_is_untouched(client, monkeypatch, tmp_path):
    ok = {"diagnosis": {"condition": "Potato late blight", "certainty": "confirmed"},
          "advisory": {"summary": "Cloud says remove plants.", "actions": ["Remove plants."], "warning": ""}}
    d = _run_cloud(monkeypatch, tmp_path, ok)
    assert d["certainty"] == "confirmed" and d["summary"] == "Cloud says remove plants."
    assert d["cloud_fallback"] is False and d["kb_advice"]  # offline advice still attached for Hindi


def test_hindi_without_translator_asks_llm_for_hindi(monkeypatch):
    from src.api import translation

    monkeypatch.setattr(translation, "_load", lambda: False)
    seen = {}

    def llm(q, docs, ctx, answer_lang="en"):
        seen["lang"] = answer_lang
        return "पशु को झुंड से अलग रखें।"

    out = voice.answer_question("पशु का कैसे ध्यान रखें", "hi", llm=llm, retrieve=lambda q, k: DOCS)
    assert seen["lang"] == "hi" and out["lang"] == "hi" and out["backend"] == "gemini"


def test_hindi_kb_answer_returns_parts_for_offline_hindi(monkeypatch):
    from src.api import translation

    monkeypatch.setattr(translation, "_load", lambda: False)
    docs = [{"doc_id": "KB-lumpy_skin_disease", "condition": "lumpy_skin_disease", "text": DOCS[0]["text"]}]
    out = voice.answer_question("पशु का कैसे ध्यान रखें", "hi", retrieve=lambda q, k: docs)
    assert out["lang"] == "en" and out["answer_parts"] and len(out["answer_parts"]) >= 2


def test_admin_farm_activity_and_data_sources(client, monkeypatch):
    from src.farm_cycle import weather
    monkeypatch.setattr(weather, "forecast", lambda place: {"available": True, "days": [{}] * 7, "data_source": "live"})
    h = admin_auth()
    farmer = client.get("/api/v1/admin/farm-activity", headers=h).json()
    assert {"farmers", "plans", "animals", "crops_grown", "data_sources"} <= set(farmer)
    names = [s["name"] for s in farmer["data_sources"]]
    assert names[0] == "Mandi prices" and any(n.startswith("Gemini") for n in names)
    assert farmer["data_sources"][0]["status"] == "unknown"  # no probe unless asked
    probed = client.get("/api/v1/admin/farm-activity?probe=true", headers=h).json()["data_sources"]
    assert probed[0]["status"] == "degraded" and "snapshot" in probed[0]["detail"]  # tests: no network -> snapshot
    assert probed[1]["status"] == "ok"
    assert client.get("/api/v1/admin/farm-activity").status_code in (401, 403)
