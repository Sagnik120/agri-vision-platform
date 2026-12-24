"""Security + reliability hardening of the HTTP API. Offline, no models, no LLM."""

import io
import os
from src.zone3_memory.db import engine

os.environ["TRANSLATION_ENABLED"] = "false"
os.environ["GEMINI_ENABLED"] = "false"
os.environ.setdefault("AGRIVISION_EXPERT_MODE", "mock")

import hashlib

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from src.api import config, hardening
from src.api.main import app
from src.api.security import issue_token
from src.zone3_memory.db import auth as auth_db
from src.zone3_memory.db import farm_memory


@pytest.fixture(autouse=True)
def _fresh_limiters():
    hardening.reset_all_limiters()
    yield
    hardening.reset_all_limiters()


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(farm_memory, "DEFAULT_DB_PATH", tmp_path / "farm.db")
    farm_memory.init_db()
    return TestClient(app)


def _png(size=(64, 64), color=(90, 160, 70)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


# --- rate limiter -----------------------------------------------------------

def test_rate_limiter_window_and_lockout():
    t = [0.0]
    lim = hardening.RateLimiter(3, window_s=10, lockout_s=60, clock=lambda: t[0])
    assert all(lim.hit("k") for _ in range(3))
    assert lim.hit("k") is False                 # 4th inside the window -> locked
    t[0] = 30
    assert lim.hit("k") is False                 # window passed but lockout (60 s) still running
    assert lim.retry_after("k") == pytest.approx(30)
    t[0] = 61
    assert lim.hit("k") is True
    assert lim.hit("other") is True              # keys are independent


# --- PIN hashing ------------------------------------------------------------

def test_pin_hash_is_salted_and_verifies():
    a, b = hardening.hash_pin("1234"), hardening.hash_pin("1234")
    assert a != b and a.startswith("pbkdf2_sha256$")
    assert hardening.verify_pin("1234", a) == (True, False)
    assert hardening.verify_pin("9999", a) == (False, False)
    assert hardening.verify_pin("1234", "pbkdf2_sha256$garbage") == (False, False)


def test_legacy_sha256_pin_is_upgraded_on_login(client):
    with engine.connect() as conn:
        conn.execute("INSERT INTO farm (farm_id, phone, pin, farmer_name) VALUES (?,?,?,?)",
                     ("L1", "9876543210", hashlib.sha256(b"4321").hexdigest(), "Old"))
    assert auth_db.login("9876543210", "4321") == "L1"
    with engine.connect() as conn:
        stored = conn.execute("SELECT pin FROM farm WHERE farm_id='L1'").fetchone()[0]
    assert stored.startswith("pbkdf2_sha256$")
    assert auth_db.login("9876543210", "4321") == "L1"
    assert auth_db.login("9876543210", "0000") is None


# --- brute force ------------------------------------------------------------

def test_pin_login_locks_out_after_repeated_failures(client):
    auth_db.signup("9123456789", "1111", "Ravi")
    for _ in range(5):
        r = client.post("/api/v1/auth/login", json={"phone": "9123456789", "pin": "0000"})
        assert r.status_code == 401
    r = client.post("/api/v1/auth/login", json={"phone": "9123456789", "pin": "1111"})
    assert r.status_code == 429                  # even the right PIN waits out the lockout
    assert int(r.headers["Retry-After"]) > 0
    assert r.json()["error"]["code"] == "rate_limited"


def test_successful_login_resets_failure_counter(client):
    auth_db.signup("9123456780", "2222", "Sita")
    for _ in range(4):
        client.post("/api/v1/auth/login", json={"phone": "9123456780", "pin": "0000"})
    assert client.post("/api/v1/auth/login", json={"phone": "9123456780", "pin": "2222"}).status_code == 200
    for _ in range(4):  # counter was reset, so 4 more failures still do not lock
        assert client.post("/api/v1/auth/login", json={"phone": "9123456780", "pin": "0000"}).status_code == 401


def test_otp_request_is_throttled(client):
    codes = [client.post("/api/v1/auth/otp/request", json={"phone": "9000000001"}).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_admin_login_throttled_and_non_ascii_is_401_not_500(client):
    r = client.post("/api/v1/admin/login", json={"username": "admin", "password": "पासवर्ड"})
    assert r.status_code == 401
    for _ in range(5):
        client.post("/api/v1/admin/login", json={"username": "admin", "password": "wrong"})
    assert client.post("/api/v1/admin/login", json={"username": "admin", "password": "wrong"}).status_code == 429


# --- upload validation ------------------------------------------------------

def test_sniff_and_validate_image_bytes():
    assert hardening.validate_image_bytes(_png())[0] == ".png"
    assert hardening.validate_image_bytes(b"<?php system($_GET['c']); ?>")[0] is None
    assert hardening.validate_image_bytes(_png()[:40])[0] is None          # truncated PNG
    bomb_ext, reason = hardening.validate_image_bytes(_png(), max_pixels=100)
    assert bomb_ext is None and "too large" in reason


def _auth(fid="F1"):
    return {"Authorization": f"Bearer {issue_token({'typ': 'session', 'sub': fid})}"}


def test_upload_with_spoofed_content_type_is_rejected(client):
    files = {"image": ("leaf.jpg", b"#!/bin/sh\necho pwned", "image/jpeg")}
    r = client.post("/api/v1/diagnoses", files=files, data={"domain": "crop"}, headers=_auth())
    assert r.status_code == 415
    assert "not a JPG" in r.json()["error"]["message"]


@pytest.mark.parametrize("sensor,ok", [
    ('{"temperature": 39.1, "activity": "low", "feed_intake": "normal"}', True),
    ('[1, 2, 3]', False),                                  # used to crash with AttributeError
    ('{"temperature": 500}', False),                       # physiologically impossible
    ('{"temperature": "hot"}', False),
    ('{"activity": "DROP TABLE"}', False),
    ('not json', False),
])
def test_sensor_payload_validation(sensor, ok):
    from fastapi import HTTPException

    from src.api.routers.diagnoses import parse_sensor
    if ok:
        assert parse_sensor(sensor)["temperature"] == 39.1
    else:
        with pytest.raises(HTTPException) as e:
            parse_sensor(sensor)
        assert e.value.status_code == 422


def test_overlong_farmer_text_rejected(client):
    files = {"image": ("leaf.png", _png(), "image/png")}
    r = client.post("/api/v1/diagnoses", files=files, data={"domain": "crop", "farmer_text": "x" * 1001},
                    headers=_auth())
    assert r.status_code == 422


def test_diagnosis_rate_limit_per_farm(client, monkeypatch):
    monkeypatch.setattr(hardening, "DIAGNOSES_PER_FARM", hardening.RateLimiter(2, 60))
    files = lambda: {"image": ("leaf.txt", b"x", "text/plain")}  # noqa: E731 - rejected before the limiter
    assert client.post("/api/v1/diagnoses", files=files(), headers=_auth()).status_code == 415
    good = lambda: {"image": ("leaf.png", b"not-really", "image/png")}  # noqa: E731
    codes = [client.post("/api/v1/diagnoses", files=good(), headers=_auth()).status_code for _ in range(3)]
    assert codes == [415, 415, 429]


# --- error schema, headers, startup guard ----------------------------------

def test_error_envelope_request_id_and_security_headers(client):
    r = client.get("/api/v1/diagnoses", headers={"X-Request-ID": "abc-123"})
    assert r.status_code == 401
    body = r.json()
    assert body["detail"] and body["error"]["code"] == "unauthorized"
    assert body["error"]["request_id"] == "abc-123" == r.headers["X-Request-ID"]
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["Cache-Control"] == "no-store"


def test_hostile_request_id_is_replaced(client):
    r = client.get("/api/v1/health", headers={"X-Request-ID": "<script>alert(1)</script>"})
    assert "<" not in r.headers["X-Request-ID"]


def test_validation_error_uses_same_envelope(client):
    r = client.post("/api/v1/auth/otp/request", json={"phone": "123"})
    assert r.status_code == 422 and r.json()["error"]["code"] == "validation_error"


def test_production_refuses_default_secrets(monkeypatch):
    monkeypatch.setenv("AGRIVISION_ENV", "production")
    for k in ("AGRIVISION_API_SECRET", "ADMIN_PASSWORD", "AGRIVISION_DEMO_LOGIN", "AGRIVISION_DEMO_OTP"):
        monkeypatch.delenv(k, raising=False)  # test the defaults, whatever the developer's .env holds
    problems = config.unsafe_production_settings(config.Settings())
    assert len(problems) == 4 and any("DEMO_LOGIN" in p for p in problems)
    monkeypatch.setenv("AGRIVISION_DEMO_LOGIN", "false")
    monkeypatch.setenv("AGRIVISION_API_SECRET", "x" * 40)
    monkeypatch.setenv("ADMIN_PASSWORD", "a-long-admin-pass")
    monkeypatch.setenv("AGRIVISION_DEMO_OTP", "false")
    assert config.unsafe_production_settings(config.Settings()) == []
    monkeypatch.setenv("AGRIVISION_ENV", "development")
    assert config.unsafe_production_settings(config.Settings(secret_key="short")) == []


def test_lifespan_runs_startup_hooks(tmp_path, monkeypatch):
    """Regression: @asynccontextmanager was on the wrong function, so the startup hint never ran."""
    import src.api.main as main
    called = []
    monkeypatch.setattr(farm_memory, "DEFAULT_DB_PATH", tmp_path / "farm.db")
    monkeypatch.setattr(main, "_warn_missing_experts", lambda: called.append(True))
    with TestClient(app):
        pass
    assert called == [True]


def test_domain_mismatch_guard():
    from src.api.diagnosis_service import domain_mismatch
    assert domain_mismatch("crop", "foot_and_mouth_disease")
    assert domain_mismatch("livestock", "Tomato Bacterial Spot")
    assert domain_mismatch("livestock", "Peach___Bacterial_spot")
    assert not domain_mismatch("crop", "Tomato Late blight")
    assert not domain_mismatch("livestock", "lumpy_skin_disease")
    assert not domain_mismatch("livestock", "foot rot")
    assert not domain_mismatch("crop", "Cowpea mosaic")
