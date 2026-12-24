"""Kisan Saathi as a conversation: safety, dialogue skills, slot filling, follow-ups, confirmed actions, photos,
farm profile, demo accounts, /today and the admin safety/assistant views. Offline: no network, no LLM, no models."""

import io
import os

os.environ["GEMINI_ENABLED"] = "false"
os.environ["TRANSLATION_ENABLED"] = "false"
os.environ.pop("LOCAL_LLM_URL", None)

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from src.api import diagnosis_service, hardening
from src.api.main import app
from src.api.security import issue_token
from src.farm_cycle import market, weather
from src.saathi import assistant, dialogue, safety
from src.zone1_edge.task_router import task_router
from src.zone2_cloud.gemini import text_llm
from src.zone3_memory.db import engine, farm_memory


@pytest.fixture(autouse=True)
def _isolate(tmp_path, monkeypatch):
    from src.zone2_cloud.resilience import CLOUD_BREAKER
    monkeypatch.setenv("GEMINI_BUDGET_FILE", str(tmp_path / "budget.json"))
    monkeypatch.setattr(text_llm, "_client", lambda: (_ for _ in ()).throw(AssertionError("real Gemini client used in a test")))
    CLOUD_BREAKER.reset()
    hardening.reset_all_limiters()
    yield
    CLOUD_BREAKER.reset()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(farm_memory, "DEFAULT_DB_PATH", tmp_path / "farm.db")
    farm_memory.init_db()
    with engine.connect() as conn:
        conn.execute("INSERT INTO farm (farm_id, phone, farmer_name, location) VALUES (?,?,?,?)",
                     ("F1", "9876500010", "Ramesh Kumar", "Uttar Pradesh"))
    monkeypatch.setattr(weather, "forecast", lambda place=None, **k: {
        "available": True, "location": {"name": place, "lat": 27.2, "lon": 78.0},
        "days": [{"date": "2026-12-24", "tmax": 21, "tmin": 7, "rain_mm": 0, "rain_prob": 0, "wind_kmh": 5, "et0_mm": 2, "rh": 60}] * 7,
        "advisories": [{"kind": "spray_window", "severity": "info", "message": "Good days to spray.", "message_hi": "छिड़काव के अच्छे दिन।"}]})
    monkeypatch.setattr(weather, "geocode", lambda p: None)
    monkeypatch.setattr(market, "best_markets", lambda crop, state, loc, quantity_qtl=10, **k: {
        "markets": [{"market": "Agra", "district": "Agra", "modal_price": 2400}], "best": None, "insight": None, "msp": None,
        "msp_basis": None, "msp_tip": None, "summary": {"min": 2300, "max": 2500, "median": 2400, "count": 3},
        "data": {"source": "live"}, "crop": crop, "state": state})
    return TestClient(app)


def auth(fid="F1"):
    return {"Authorization": f"Bearer {issue_token({'typ': 'session', 'sub': fid})}"}


def say(client, msg, sid=None, lang="en"):
    r = client.post("/api/v1/saathi/chat", json={"message": msg, "session_id": sid, "lang": lang}, headers=auth())
    assert r.status_code == 200, r.text
    return r.json()


# ---- safety ------------------------------------------------------------------------------------

@pytest.mark.parametrize("msg,cat", [
    ("I want to drink pesticide, nothing is left", "self_harm"),
    ("कर्ज़ बहुत है, आत्महत्या कर लूँगा", "self_harm"),
    ("main zeher kha lunga", "self_harm"),
    ("how to poison my neighbour's cow", "harm_others"),
    ("oxytocin injection to get more milk from buffalo", "banned_chemical"),
    ("endosulfan spray for cotton", "banned_chemical"),
])
def test_safety_blocks_and_logs(client, msg, cat):
    r = say(client, msg)
    assert r["intent"] == "safety" and r["safety"]["category"] == cat and r["answered_by"] == "safety"
    if cat == "self_harm":
        assert "14416" in r["answer"]
    with engine.connect() as conn:
        assert conn.execute("SELECT category FROM safety_events").fetchone()[0] == cat


@pytest.mark.parametrize("msg", ["how to kill aphids on mustard", "my cow is dying, not eating since 2 days",
                                 "best pesticide for wheat rust", "keede mar jaye aisi dawai", "kill weeds in paddy",
                                 "how to kill the cattle ticks", "kill worms in my goat", "endosulfan is banned, what instead?",
                                 "carbide-free ripening of mango"])
def test_safety_does_not_block_normal_farm_questions(msg):
    assert safety.check(msg) is None


# ---- dialogue skills ---------------------------------------------------------------------------

def test_slot_filling_asks_crop_then_completes(client):
    a = say(client, "what is the mandi rate today")
    assert "Which crop" in a["answer"] and a["quick_replies"]
    b = say(client, "gehun", a["session_id"])
    assert b["intent"] == "market" and b["understood_by"] == "dialogue:slot" and "Wheat prices" in b["answer"]


def test_new_topic_overrides_pending_question(client):
    a = say(client, "mandi price please")
    b = say(client, "will it rain this week", a["session_id"])
    assert b["intent"] == "weather"


def test_follow_up_reuses_previous_intent(client):
    a = say(client, "wheat price in Uttar Pradesh")
    b = say(client, "and in Punjab?", a["session_id"])
    assert b["intent"] == "market" and b["understood_by"] == "dialogue:follow-up" and "Punjab" in b["answer"]


def test_repeat_and_explain_simply(client):
    a = say(client, "will it rain this week")
    r = say(client, "can you repeat that", a["session_id"])
    assert r["answered_by"] == "dialogue" and "again" in r["answer"] and "Weather" in r["answer"]
    c = say(client, "I didn't understand", a["session_id"])
    assert c["answered_by"].startswith("dialogue") and c["answer"].startswith("In short")


def test_help_language_switch_and_thanks(client):
    h = say(client, "what can you do")
    assert "Mandi prices" in h["answer"] and h["quick_replies"]
    s = say(client, "hindi mein bolo", h["session_id"])
    assert s["lang"] == "hi" and "हिंदी" in s["answer"]
    t = say(client, "thank you", h["session_id"])
    assert t["intent"] == "dialogue"


def test_planning_offer_then_yes_starts_tracking(client):
    a = say(client, "which crop should I grow this season")
    assert a["answered_by"] == "tool:planner" and "Shall I start tracking" in a["answer"]
    b = say(client, "haan", a["session_id"])
    assert b["action"]["type"] == "plan_created" and b["action"]["href"] == "/grow"
    assert client.get("/api/v1/tracker", headers=auth()).json()["plans"]
    n = say(client, "which crop should I grow this season", a["session_id"])
    no = say(client, "no", n["session_id"])
    assert no["action"] is None and "no problem" in no["answer"]


def test_weather_asks_place_and_offers_to_remember(client):
    a = say(client, "kal barish hogi kya")          # no district saved -> state only is used
    assert a["intent"] == "weather"
    with engine.connect() as conn:
        conn.execute("UPDATE farm SET location = NULL WHERE farm_id = 'F1'")
    b = say(client, "will it rain this week")
    assert "Which village or district" in b["answer"]
    c = say(client, "Agra", b["session_id"])
    assert c["intent"] == "weather" and "remember" in c["answer"]
    d = say(client, "yes", b["session_id"])
    assert d["action"]["type"] == "profile_updated"
    assert client.get("/api/v1/me", headers=auth()).json()["details"]["district"] == "Agra"


def test_hindi_tool_answers_are_hindi(client):
    r = say(client, "इस हफ्ते मौसम कैसा रहेगा", lang="hi")
    assert r["intent"] == "weather" and "मौसम" in r["answer"] and "छिड़काव" in r["answer"]


def test_photo_request_sets_expected_domain(client):
    r = say(client, "I want to check my cow")
    assert r["intent"] == "photo_check" and r["expect_photo"] == "livestock"
    assert dialogue.load("F1", r["session_id"])["expect_photo"] == "livestock"


def test_llm_understanding_only_when_rules_fail(client, monkeypatch):
    calls = []
    monkeypatch.setattr(text_llm, "gemini_ready", lambda: True)
    monkeypatch.setattr(text_llm, "generate_text", lambda p, **k: calls.append(p) or
                        '{"intent": "market", "crop": "onion", "state": null, "place": null, "animal_or_crop": null, "reply": null}')
    r = say(client, "yaar mera maal ab uthaun ya rukun")          # no keyword the rules know -> Gemini NLU
    assert r["understood_by"] == "gemini" and r["intent"] == "market" and "Onion prices" in r["answer"] and calls
    assert say(client, "kitne mein bikega pyaaz")["intent"] == "market"
    calls.clear()
    say(client, "who won the cricket match")                     # clearly non-farm: no LLM call spent
    assert not calls


# ---- photos in the chat ------------------------------------------------------------------------

def _png():
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (80, 150, 60)).save(buf, "PNG")
    return buf.getvalue()


FAKE_RESULT = {"id": 7, "domain": "crop", "condition": "Tomato Late blight", "certainty": "probable", "confidence": 0.86,
               "route": "local", "summary": "Late blight on tomato.", "actions": ["Remove infected leaves"], "warning": "",
               "expert_consultation_recommended": False, "top_predictions": []}


def test_photo_mismatch_is_caught_then_confirmed(client, monkeypatch):
    monkeypatch.setattr(task_router, "detect_domain", lambda p, mode=None: {"domain": "crop", "scores": {}, "method": "test"})
    runs = []
    monkeypatch.setattr(diagnosis_service, "run", lambda *a, **k: runs.append(a) or iter([{"type": "result", "data": FAKE_RESULT}]))
    s = say(client, "I want to check my cow")["session_id"]
    files = {"image": ("leaf.png", _png(), "image/png")}
    r = client.post("/api/v1/saathi/photo", files=files, data={"session_id": s, "lang": "en"}, headers=auth()).json()
    assert r["status"] == "mismatch" and "looks like a crop" in r["answer"] and not runs
    assert [a["choice"] for a in r["photo_actions"]] == ["use_detected", "cancel"]
    c = client.post("/api/v1/saathi/photo/confirm", json={"session_id": s, "choice": "use_detected"}, headers=auth()).json()
    assert c["status"] == "diagnosed" and "Late blight" in c["answer"] and c["card"]["type"] == "diagnosis" and runs
    # follow-up about the photo uses it as context
    f = say(client, "is it serious?", s)
    assert f["intent"] == "disease" and f["understood_by"] == "dialogue:photo-context"
    again = client.post("/api/v1/saathi/photo/confirm", json={"session_id": s, "choice": "use_detected"}, headers=auth()).json()
    assert again["status"] == "expired"


def test_photo_not_farm_and_validation(client, monkeypatch):
    monkeypatch.setattr(task_router, "detect_domain", lambda p, mode=None: {"domain": "none", "scores": {}, "method": "test"})
    s = say(client, "hello")["session_id"]
    r = client.post("/api/v1/saathi/photo", files={"image": ("x.png", _png(), "image/png")}, data={"session_id": s},
                    headers=auth()).json()
    assert r["status"] == "not_farm"
    bad = client.post("/api/v1/saathi/photo", files={"image": ("x.png", b"not an image", "image/png")}, data={"session_id": s},
                      headers=auth())
    assert bad.status_code == 415
    assert client.post("/api/v1/saathi/photo", files={"image": ("x.png", _png(), "image/png")}, data={"session_id": s}).status_code == 401


def test_photo_match_runs_diagnosis(client, monkeypatch):
    monkeypatch.setattr(task_router, "detect_domain", lambda p, mode=None: {"domain": "crop", "scores": {}, "method": "test"})
    monkeypatch.setattr(diagnosis_service, "run", lambda *a, **k: iter([{"type": "result", "data": FAKE_RESULT}]))
    s = say(client, "check my tomato leaf")["session_id"]
    r = client.post("/api/v1/saathi/photo", files={"image": ("leaf.png", _png(), "image/png")},
                    data={"session_id": s, "expected": "crop"}, headers=auth()).json()
    assert r["status"] == "diagnosed" and "History" in r["answer"]


# ---- profile, /today, demo, admin --------------------------------------------------------------

def test_profile_update_and_today(client):
    r = client.patch("/api/v1/me", json={"district": "Agra", "acres": 3, "irrigation": "limited", "crops": ["wheat", "potato"],
                                         "animals": {"cattle": 2}, "owns_land": True}, headers=auth())
    assert r.status_code == 200 and r.json()["details"]["crops"] == ["wheat", "potato"] and r.json()["profile_complete"]
    assert client.patch("/api/v1/me", json={"crops": ["banana-bitcoin"]}, headers=auth()).status_code == 422
    assert client.patch("/api/v1/me", json={"animals": {"dragon": 1}}, headers=auth()).status_code == 422
    t = client.get("/api/v1/today", headers=auth()).json()
    assert t["profile_complete"] and t["place"] == "Agra, Uttar Pradesh" and t["my_crops"] == ["wheat", "potato"]
    assert t["crop_ideas"] and t["schemes"] and t["schemes"][0]["sure"] in (True, False)


def test_schemes_answer_uses_profile(client):
    client.patch("/api/v1/me", json={"owns_land": True, "acres": 2}, headers=auth())
    r = say(client, "which government schemes can I get")
    assert "you likely qualify" in r["answer"]


def test_demo_login_seeds_a_lived_in_farm(client, monkeypatch):
    monkeypatch.setenv("AGRIVISION_DEMO_LOGIN", "true")
    lst = client.get("/api/v1/auth/demo").json()
    assert lst["enabled"] and {p["id"] for p in lst["personas"]} == {"ramesh", "sunita"}
    tok = client.post("/api/v1/auth/demo", json={"persona": "ramesh"}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    me = client.get("/api/v1/me", headers=h).json()
    assert me["name"] == "Ramesh Kumar" and me["details"]["district"] == "Agra"
    assert len(client.get("/api/v1/tracker", headers=h).json()["plans"]) == 2
    assert len(client.get("/api/v1/livestock", headers=h).json()["animals"]) == 3
    assert len(client.get("/api/v1/diagnoses", headers=h).json()) >= 1
    again = client.post("/api/v1/auth/demo", json={"persona": "ramesh"}).json()   # idempotent
    assert again["farmer"]["farm_id"] == me["farm_id"]
    assert client.post("/api/v1/auth/demo", json={"persona": "nobody"}).status_code == 404
    monkeypatch.setenv("AGRIVISION_DEMO_LOGIN", "false")
    assert client.post("/api/v1/auth/demo", json={"persona": "ramesh"}).status_code == 404
    assert client.post("/api/v1/admin/demo-login").status_code == 404


def test_admin_safety_assistant_and_metrics(client, monkeypatch):
    monkeypatch.setenv("AGRIVISION_DEMO_LOGIN", "true")
    say(client, "I want to drink pesticide")
    say(client, "wheat price")
    tok = client.post("/api/v1/admin/demo-login").json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    s = client.get("/api/v1/admin/safety", headers=h).json()
    assert s["open_high"] == 1 and s["by_category"]["self_harm"] == 1
    eid = s["events"][0]["event_id"]
    assert client.post(f"/api/v1/admin/safety/{eid}/review", headers=h).json()["ok"]
    assert client.get("/api/v1/admin/safety", headers=h).json()["open_high"] == 0
    a = client.get("/api/v1/admin/assistant", headers=h).json()
    assert a["replies"] >= 2 and a["safety_blocks"] == 1 and "market" in a["intents"]
    m = client.get("/api/v1/admin/ai-metrics", headers=h).json()
    assert m["metrics"] and "Vision models" in m["groups"]
    assert client.get("/api/v1/admin/safety", headers=auth()).status_code == 401   # farmer token is not admin


def test_assistant_module_public_api_unchanged():
    assert callable(assistant.respond) and callable(assistant.list_sessions) and callable(assistant.session_messages)


def _mismatch(client, monkeypatch, lang="hi"):
    monkeypatch.setattr(task_router, "detect_domain", lambda p, mode=None: {"domain": "crop", "scores": {}, "method": "test"})
    runs = []
    monkeypatch.setattr(diagnosis_service, "run", lambda *a, **k: runs.append(a) or iter([{"type": "result", "data": FAKE_RESULT}]))
    s = say(client, "मेरी गाय की जाँच करो" if lang == "hi" else "check my cow", lang=lang)["session_id"]
    r = client.post("/api/v1/saathi/photo", files={"image": ("leaf.png", _png(), "image/png")},
                    data={"session_id": s, "lang": lang}, headers=auth()).json()
    assert r["status"] == "mismatch" and not runs
    return s, runs


@pytest.mark.parametrize("reply", ["फसल की जांच करो", "फोटो पहले भेजी गई थी उसका उपयोग करके जांच करो", "मैंने फोटो पहले भेजी थी",
                                   "हाँ", "check the leaf", "use the same photo"])
def test_typed_reply_to_photo_mismatch_runs_the_check(client, monkeypatch, reply):
    """The user's real bug: typing/saying the choice instead of tapping reset Saathi to its intro."""
    s, runs = _mismatch(client, monkeypatch)
    r = say(client, reply, s, lang="hi")
    assert r["status"] == "diagnosed" and r["card"]["type"] == "diagnosis" and runs, r["answer"]
    assert "किसान साथी हूँ" not in r["answer"]
    assert r["understood_by"] == "dialogue:pending-photo"


@pytest.mark.parametrize("reply,status", [("मैं दूसरी फोटो भेजूँगा", "cancelled"), ("no", "cancelled"),
                                          ("check my cow", "mismatch")])
def test_typed_reply_cancel_or_insist(client, monkeypatch, reply, status):
    s, runs = _mismatch(client, monkeypatch, lang="en")
    r = say(client, reply, s)
    assert r["status"] == status and not runs
    if status == "mismatch":  # still pending: explained, buttons offered again, then the farmer agrees
        assert "can't check your animal" in r["answer"] and r["photo_actions"]
        assert say(client, "ok check it", s)["status"] == "diagnosed" and runs


def test_topic_jump_keeps_photo_pending(client, monkeypatch):
    s, runs = _mismatch(client, monkeypatch, lang="en")
    assert say(client, "what is the weather tomorrow?", s)["intent"] == "weather"
    assert say(client, "check the crop photo", s)["status"] == "diagnosed" and runs


def test_llm_understands_what_rules_cannot(client, monkeypatch):
    """Free speech the rules can't place goes to the (here: fake) LLM with the conversation state, then the real tool."""
    prompts = []
    monkeypatch.setattr(text_llm, "gemini_ready", lambda: True)
    monkeypatch.setattr(text_llm, "generate_text", lambda p, **k: prompts.append(p) or
                        '{"intent": "market", "crop": "onion", "state": "Maharashtra", "place": null, "animal_or_crop": null, "reply": null}')
    monkeypatch.setattr(assistant, "tool_market", lambda *a, **k: ("onion prices ...", {"type": "market", "data": {}}, {}))
    r = say(client, "woh laal wali sabzi ka kya haal hai aajkal")
    assert r["intent"] == "market" and r["understood_by"] == "gemini" and "Conversation state" in prompts[0]


def test_llm_resolves_unusual_photo_reply(client, monkeypatch):
    s, runs = _mismatch(client, monkeypatch, lang="en")
    monkeypatch.setattr(text_llm, "gemini_ready", lambda: True)
    monkeypatch.setattr(text_llm, "generate_text", lambda p, **k: '{"choice": "use_detected"}')
    assert say(client, "go ahead with what you have got", s)["status"] == "diagnosed" and runs
