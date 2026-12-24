"""Admin portal: platform-wide analytics, farmer and diagnosis browsing, system health.

Read-only by design — the admin can inspect and export, never edit farm records.
Auth is a separate login (ADMIN_USERNAME / ADMIN_PASSWORD) issuing an "admin" token.
"""

from __future__ import annotations

import csv
import hmac
import io
import os
import platform
import time
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from src.api import alerts as region_alerts
from src.api import diagnosis_service, hardening, translation
from src.api.config import PROJECT_ROOT, settings
from src.api.security import issue_token, read_token
from src.zone1_edge import config as zone1_config
from src.zone3_memory.db import engine, farm_memory

router = APIRouter(prefix="/admin", tags=["admin"])
_bearer = HTTPBearer(auto_error=False)
_STARTED_AT = time.time()


def current_admin(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> str:
    claims = read_token(creds.credentials) if creds else None
    if not claims or claims.get("typ") != "admin":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Admin session expired. Please log in again.")
    return claims["sub"]


class AdminLogin(BaseModel):
    username: str = Field(max_length=128)
    password: str = Field(max_length=256)


@router.post("/login")
def login(body: AdminLogin, request: Request) -> dict:
    ip = hardening.client_ip(request)
    wait = hardening.ADMIN_LOGIN_FAILS.retry_after(ip)
    if wait:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed logins. Try again later.",
                            headers={"Retry-After": str(int(wait) + 1)})
    # Compare bytes: compare_digest raises TypeError on non-ASCII str (a 500 instead of a 401).
    ok_user = hmac.compare_digest(body.username.strip().encode(), settings.admin_username.encode())
    ok_pass = hmac.compare_digest(body.password.encode(), settings.admin_password.encode())
    if not (ok_user and ok_pass):
        hardening.ADMIN_LOGIN_FAILS.hit(ip)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Username or password is incorrect.")
    token = issue_token({"typ": "admin", "sub": settings.admin_username}, ttl=settings.admin_token_ttl_seconds)
    return {"token": token, "username": settings.admin_username}


# ---------------------------------------------------------------------------
# Data access
# ---------------------------------------------------------------------------

def _connect():
    return engine.connect()


_ALL_CHECKS_SQL = """
    SELECT o.observation_id, o.farm_id, o.created_at, o.domain, o.route, o.visual_confidence,
           o.image_prediction, o.farmer_text, o.sensor_json,
           d.condition, d.certainty, d.final_confidence,
           a.summary, a.source,
           f.farmer_name, f.phone, f.location
    FROM observations o
    JOIN diagnoses d ON o.observation_id = d.observation_id
    LEFT JOIN advisories a ON d.diagnosis_id = a.diagnosis_id
    LEFT JOIN farm f ON o.farm_id = f.farm_id
"""


def _all_checks() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(_ALL_CHECKS_SQL + " ORDER BY o.created_at DESC, o.observation_id DESC").fetchall()
    return [dict(r) for r in rows]


def _farmers() -> list[dict]:
    with _connect() as conn:
        rows = conn.execute("SELECT farm_id, phone, farmer_name, location, created_at FROM farm").fetchall()
    return [dict(r) for r in rows]


def _is_healthy(condition: str | None) -> bool:
    return "healthy" in (condition or "").lower()


def _parse(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace(" ", "T")).replace(tzinfo=timezone.utc)


def _mask(phone: str | None) -> str:
    return f"{phone[:2]}••••••{phone[-2:]}" if phone and len(phone) >= 6 else (phone or "")


def _check_row(r: dict) -> dict:
    return {
        "id": r["observation_id"],
        "created_at": r["created_at"],
        "farm_id": r["farm_id"],
        "farmer_name": r["farmer_name"] or "—",
        "region": r["location"],
        "domain": r["domain"],
        "route": r["route"],
        "condition": diagnosis_service.clean_label(r["condition"]),
        "certainty": r["certainty"],
        "confidence": r["final_confidence"] or 0.0,
        "visual_confidence": r["visual_confidence"] or 0.0,
        "healthy": _is_healthy(r["condition"]),
        "summary": r["summary"] or "",
        "farmer_text": r["farmer_text"] or "",
        "has_sensor": bool(r["sensor_json"]),
        "has_image": diagnosis_service.image_path_for(r["observation_id"]) is not None,
    }


# ---------------------------------------------------------------------------
# Analytics
# ---------------------------------------------------------------------------

@router.post("/demo-login")
def demo_login() -> dict:
    """One-tap admin login for demos (AGRIVISION_DEMO_LOGIN); never available in production."""
    from src.api import demo
    if not demo.enabled():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Demo accounts are turned off.")
    for pid in demo.PERSONAS:  # make sure the portal has data to show
        demo.ensure(pid)
    return {"token": issue_token({"typ": "admin", "sub": settings.admin_username}, ttl=settings.admin_token_ttl_seconds),
            "username": settings.admin_username, "demo": True}


@router.get("/overview")
def overview(days: int = Query(30, ge=1, le=365), _: str = Depends(current_admin)) -> dict:
    checks = _all_checks()
    farmers = _farmers()
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=days)
    prev_since = since - timedelta(days=days)

    in_window = [c for c in checks if _parse(c["created_at"]) >= since]
    in_prev = [c for c in checks if prev_since <= _parse(c["created_at"]) < since]

    def summarize(rows: list[dict]) -> dict:
        total = len(rows)
        healthy = sum(1 for r in rows if _is_healthy(r["condition"]))
        confs = [r["final_confidence"] or 0.0 for r in rows]
        return {
            "checks": total,
            "crop": sum(1 for r in rows if r["domain"] == "crop"),
            "livestock": sum(1 for r in rows if r["domain"] == "livestock"),
            "healthy": healthy,
            "attention": total - healthy,
            "local": sum(1 for r in rows if r["route"] == "local"),
            "cloud": sum(1 for r in rows if r["route"] == "cloud"),
            "avg_confidence": round(sum(confs) / total, 4) if total else 0.0,
            "low_confidence": sum(1 for c in confs if c < 0.5),
            "active_farmers": len({r["farm_id"] for r in rows}),
            "with_notes": sum(1 for r in rows if (r["farmer_text"] or "").strip()),
            "with_sensor": sum(1 for r in rows if r["sensor_json"]),
        }

    # Daily series (UTC dates), zero-filled so the chart has no gaps.
    daily: dict[str, Counter] = defaultdict(Counter)
    for c in in_window:
        day = _parse(c["created_at"]).date().isoformat()
        daily[day][c["domain"]] += 1
        daily[day]["attention"] += 0 if _is_healthy(c["condition"]) else 1
    series = []
    for i in range(days - 1, -1, -1):
        d = (now - timedelta(days=i)).date().isoformat()
        series.append({"date": d, "crop": daily[d]["crop"], "livestock": daily[d]["livestock"], "attention": daily[d]["attention"]})

    cond_stats: dict[str, dict] = {}
    for c in in_window:
        name = diagnosis_service.clean_label(c["condition"])
        s = cond_stats.setdefault(name, {"condition": name, "domain": c["domain"], "count": 0, "conf_sum": 0.0, "cloud": 0})
        s["count"] += 1
        s["conf_sum"] += c["final_confidence"] or 0.0
        s["cloud"] += c["route"] == "cloud"
    top_conditions = sorted(
        ({"condition": s["condition"], "domain": s["domain"], "count": s["count"],
          "avg_confidence": round(s["conf_sum"] / s["count"], 4), "cloud": s["cloud"],
          "healthy": _is_healthy(s["condition"])} for s in cond_stats.values()),
        key=lambda x: -x["count"],
    )[:10]

    region_checks = Counter((c["location"] or "Unknown") for c in in_window)
    region_attention = Counter((c["location"] or "Unknown") for c in in_window if not _is_healthy(c["condition"]))
    region_farmers = Counter((f["location"] or "Unknown") for f in farmers)
    regions = sorted(
        ({"region": r, "farmers": region_farmers.get(r, 0), "checks": region_checks.get(r, 0),
          "attention": region_attention.get(r, 0)} for r in set(region_checks) | set(region_farmers)),
        key=lambda x: (-x["checks"], -x["farmers"]),
    )

    buckets = [0] * 10
    for c in in_window:
        buckets[min(9, int((c["final_confidence"] or 0.0) * 10))] += 1

    hours = [0] * 24
    for c in in_window:
        # IST view of activity: when do farmers actually use the app?
        hours[(_parse(c["created_at"]) + timedelta(hours=5, minutes=30)).hour] += 1

    new_farmers = sum(1 for f in farmers if f["created_at"] and _parse(f["created_at"]) >= since)

    # Outbreak watch: an attention-worthy condition seen 3+ times in the last 7 days in one region.
    week = now - timedelta(days=7)
    cluster = Counter(
        (diagnosis_service.clean_label(c["condition"]), c["location"] or "Unknown")
        for c in checks if _parse(c["created_at"]) >= week and not _is_healthy(c["condition"])
    )
    alerts = [{"condition": k[0], "region": k[1], "count": v} for k, v in cluster.most_common() if v >= 3]

    return {
        "days": days,
        "generated_at": now.isoformat(),
        "totals": {"farmers": len(farmers), "new_farmers": new_farmers, "all_time_checks": len(checks)},
        "current": summarize(in_window),
        "previous": summarize(in_prev),
        "daily": series,
        "top_conditions": top_conditions,
        "regions": regions,
        "confidence_buckets": buckets,
        "hours_ist": hours,
        "alerts": alerts,
        "recent": [_check_row(c) for c in checks[:8]],
    }


# ---------------------------------------------------------------------------
# Browsing
# ---------------------------------------------------------------------------

@router.get("/farmers")
def farmers(_: str = Depends(current_admin)) -> list[dict]:
    checks = _all_checks()
    per_farm: dict[str, list[dict]] = defaultdict(list)
    for c in checks:
        per_farm[c["farm_id"]].append(c)
    out = []
    for f in _farmers():
        rows = per_farm.get(f["farm_id"], [])
        out.append({
            "farm_id": f["farm_id"],
            "name": f["farmer_name"] or "—",
            "phone": _mask(f["phone"]),
            "region": f["location"],
            "created_at": f["created_at"],
            "checks": len(rows),
            "crop": sum(1 for r in rows if r["domain"] == "crop"),
            "livestock": sum(1 for r in rows if r["domain"] == "livestock"),
            "attention": sum(1 for r in rows if not _is_healthy(r["condition"])),
            "last_check_at": rows[0]["created_at"] if rows else None,
        })
    return sorted(out, key=lambda x: (x["last_check_at"] or "", x["created_at"] or ""), reverse=True)


@router.get("/farmers/{farm_id}")
def farmer_detail(farm_id: str, _: str = Depends(current_admin)) -> dict:
    f = next((x for x in _farmers() if x["farm_id"] == farm_id), None)
    if not f:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Farmer not found.")
    rows = [c for c in _all_checks() if c["farm_id"] == farm_id]
    return {
        "farm_id": farm_id, "name": f["farmer_name"] or "—", "phone": _mask(f["phone"]),
        "region": f["location"], "created_at": f["created_at"],
        "checks": [_check_row(r) for r in rows],
    }


@router.get("/diagnoses")
def diagnoses(_: str = Depends(current_admin)) -> list[dict]:
    return [_check_row(c) for c in _all_checks()]


@router.get("/diagnoses/{observation_id}")
def diagnosis_detail(observation_id: int, _: str = Depends(current_admin)) -> dict:
    row = next((c for c in _all_checks() if c["observation_id"] == observation_id), None)
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Record not found.")
    detail = diagnosis_service.load_detail(row["farm_id"], observation_id) or {}
    return {**detail, "farmer_name": row["farmer_name"] or "—", "region": row["location"], "farm_id": row["farm_id"]}


@router.get("/diagnoses/{observation_id}/image")
def diagnosis_image(observation_id: int, token: str = Query(...)) -> FileResponse:
    claims = read_token(token)
    if not claims or claims.get("typ") != "admin":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Unauthorized.")
    path = diagnosis_service.image_path_for(observation_id)
    if not path:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No photo for this record.")
    return FileResponse(path)


@router.get("/export.csv")
def export_csv(_: str = Depends(current_admin)) -> StreamingResponse:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "created_at_utc", "farmer", "region", "domain", "route", "condition", "certainty",
                "confidence", "visual_confidence", "healthy", "farmer_text", "summary"])
    for c in _all_checks():
        r = _check_row(c)
        w.writerow([r["id"], r["created_at"], r["farmer_name"], r["region"] or "", r["domain"], r["route"],
                    r["condition"], r["certainty"] or "", f"{r['confidence']:.4f}", f"{r['visual_confidence']:.4f}",
                    r["healthy"], r["farmer_text"], r["summary"]])
    return StreamingResponse(
        iter([buf.getvalue()]), media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="agrivision-checks-{datetime.now():%Y%m%d}.csv"'},
    )


# ---------------------------------------------------------------------------
# System health
# ---------------------------------------------------------------------------

def _dir_stats(path) -> tuple[int, int]:
    if not path.exists():
        return 0, 0
    files = [p for p in path.rglob("*") if p.is_file()]
    return len(files), sum(p.stat().st_size for p in files)


def _llm_status() -> dict:
    backend = os.environ.get("ADVISORY_BACKEND", "gemini").lower()
    url = os.environ.get("LOCAL_LLM_URL", "").rstrip("/")
    info = {"backend": backend, "model": os.environ.get("LOCAL_LLM_MODEL", ""), "configured": bool(url),
            "reachable": None, "latency_ms": None}
    if backend != "local_llm" or not url:
        return info
    req = urllib.request.Request(f"{url}/models")
    key = os.environ.get("LOCAL_LLM_API_KEY")
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=2) as resp:  # noqa: S310 - configured endpoint
            info["reachable"] = resp.status == 200
    except Exception:  # noqa: BLE001 - any failure means "not reachable"
        info["reachable"] = False
    info["latency_ms"] = round((time.perf_counter() - started) * 1000)
    return info


def _db_host() -> str | None:
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith("postgres"):
        return None
    host = url.split("@")[-1].split("/")[0].split(":")[0]
    return "Neon (cloud)" if "neon.tech" in host else "managed / self-hosted"


@router.get("/system")
def system(_: str = Depends(current_admin)) -> dict:
    models_dir = PROJECT_ROOT / "models_cache"
    model_parts = {
        "crop_model": models_dir / "crop_model",
        "livestock_model (CLIP router)": models_dir / "livestock_model",
        "moe/crop_row": models_dir / "moe" / "crop_row",
        "moe/crop_perennial": models_dir / "moe" / "crop_perennial",
        "moe/livestock_fmd": models_dir / "moe" / "livestock_fmd",
        "moe/livestock_lsd": models_dir / "moe" / "livestock_lsd",
    }
    model_parts["llm/agrivision-qwen-lora (offline LLM)"] = models_dir / "llm" / "agrivision-qwen-lora"
    legacy = {"crop_model", "livestock_model (CLIP router)"}  # pre-MoE single models: listed only if installed
    models = []
    for name, path in model_parts.items():
        _, size = _dir_stats(path)
        present = path.exists() and size > 0
        if name in legacy and not present:
            continue
        models.append({"name": name, "present": present, "size_bytes": size})

    uploads_n, uploads_bytes = _dir_stats(settings.upload_dir)
    db = farm_memory.DEFAULT_DB_PATH
    gemini_ready = (
        os.environ.get("GEMINI_ENABLED", "false").lower() == "true"
        and bool(os.environ.get("GEMINI_API_KEY"))
        and os.environ.get("GEMINI_API_KEY") != "your_gemini_api_key_here"
    )
    return {
        "api": {"version": "1.0.0", "uptime_s": round(time.time() - _STARTED_AT), "python": platform.python_version(),
                "platform": f"{platform.system()} {platform.machine()}"},
        "vision": {"expert_mode": settings.expert_mode,
                   "moe_enabled": os.environ.get("AGRIVISION_MOE_ENABLED", "auto"),
                   "moe_routing": " / ".join(f"{d} {r}" for d, r in zone1_config.MOE_ROUTING_BY_DOMAIN.items())},
        "llm": _llm_status(),
        "gemini_ready": gemini_ready,
        "rag_backend": os.environ.get("RAG_BACKEND", "auto"),
        "weather_enabled": os.environ.get("WEATHER_ENABLED", "false").lower() == "true",
        "translation": translation.status(),
        "demo_otp": settings.demo_otp,
        "default_admin_password": settings.admin_password == "agrivision-admin",
        "storage": {"db_engine": "PostgreSQL" if os.environ.get("DATABASE_URL", "").startswith("postgres") else "SQLite",
                    "db_host": _db_host(),
                    "db_bytes": db.stat().st_size if db.exists() else 0, "uploads_files": uploads_n,
                    "uploads_bytes": uploads_bytes},
        "models": models,
    }


# ---------------------------------------------------------------------------
# Region alerts (shown to farmers on the dashboard, /alerts and in the voice briefing)
# ---------------------------------------------------------------------------

class AlertIn(BaseModel):
    region: str | None = None
    domain: str | None = None
    severity: str = "medium"
    title: str
    message: str
    title_hi: str | None = None
    message_hi: str | None = None
    days: int = 14


@router.get("/alerts")
def list_alerts(_: str = Depends(current_admin)) -> list[dict]:
    return region_alerts.list_admin_alerts(include_expired=True)


@router.post("/alerts", status_code=status.HTTP_201_CREATED)
def create_alert(body: AlertIn, _: str = Depends(current_admin)) -> dict:
    from src.zone1_edge.context.farm_context import INDIAN_REGIONS

    if body.region and body.region not in INDIAN_REGIONS:
        raise HTTPException(422, "Unknown region.")
    if body.domain not in (None, "", "crop", "livestock"):
        raise HTTPException(422, "domain must be crop or livestock.")
    if body.severity not in ("low", "medium", "high"):
        raise HTTPException(422, "severity must be low, medium or high.")
    if not body.title.strip() or not body.message.strip():
        raise HTTPException(422, "Title and message are required.")
    return region_alerts.create_admin_alert(
        body.region, body.domain or None, body.severity, body.title.strip(), body.message.strip(),
        (body.title_hi or "").strip() or None, (body.message_hi or "").strip() or None, max(1, min(body.days, 90)),
    )


@router.delete("/alerts/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_alert(alert_id: int, _: str = Depends(current_admin)) -> None:
    if not region_alerts.delete_admin_alert(alert_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found.")


# ---------------------------------------------------------------------------
# AI quality, safety and assistant analytics (v3)
# ---------------------------------------------------------------------------

@router.get("/ai-metrics")
def ai_metrics(_: str = Depends(current_admin)) -> dict:
    """Offline evaluation + benchmark results (eval/results, bench/results), curated by eval/summarize_metrics.py."""
    from src.api import metrics_summary
    return metrics_summary.build()


def _since(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")


@router.get("/safety")
def safety_events(days: int = Query(30, ge=1, le=365), _: str = Depends(current_admin)) -> dict:
    since = _since(days)
    with _connect() as conn:
        rows = conn.execute("SELECT event_id, farm_id, session_id, source, category, severity, excerpt, action, region, reviewed, "
                            "created_at FROM safety_events WHERE created_at >= ? ORDER BY event_id DESC LIMIT 200", (since,)).fetchall()
    cols = ("event_id", "farm_id", "session_id", "source", "category", "severity", "excerpt", "action", "region", "reviewed", "created_at")
    events = [dict(zip(cols, tuple(r))) for r in rows]
    for e in events:
        e["reviewed"] = bool(e["reviewed"])
        e["farm_id"] = (e["farm_id"] or "")[:8] or None  # enough to cross-reference, not a full identifier
    week = _since(7)
    open_high = [e for e in events if e["severity"] == "high" and not e["reviewed"] and e["created_at"] >= week]
    by_cat = Counter(e["category"] for e in events)
    by_region = Counter(e["region"] for e in events if e["category"] == "notifiable_disease" and e["region"])
    return {"days": days, "total": len(events), "open_high": len(open_high), "by_category": dict(by_cat),
            "by_severity": dict(Counter(e["severity"] for e in events)), "notifiable_by_region": dict(by_region),
            "events": events}


@router.post("/safety/{event_id}/review")
def review_safety_event(event_id: int, _: str = Depends(current_admin)) -> dict:
    with _connect() as conn:
        cur = conn.execute("UPDATE safety_events SET reviewed = 1 WHERE event_id = ?", (event_id,))
        if getattr(cur, "rowcount", 1) == 0:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Event not found.")
    return {"ok": True}


@router.get("/assistant")
def assistant_analytics(days: int = Query(30, ge=1, le=365), _: str = Depends(current_admin)) -> dict:
    """Kisan Saathi usage + quality signals from chat metadata, and farm-cycle feature adoption."""
    import json as _json

    from src.zone2_cloud.gemini import text_llm
    since = _since(days)
    with _connect() as conn:
        rows = conn.execute("SELECT session_id, farm_id, meta_json, created_at FROM chat_messages WHERE role = 'assistant' "
                            "AND created_at >= ?", (since,)).fetchall()
        plans = conn.execute("SELECT crop, COUNT(*) FROM crop_plans WHERE status = 'active' GROUP BY crop").fetchall()
        animals = conn.execute("SELECT species, COUNT(*) FROM livestock GROUP BY species").fetchall()
        profiles = conn.execute("SELECT COUNT(*) FROM farm_profile WHERE district IS NOT NULL").fetchone()[0]
        farms = conn.execute("SELECT COUNT(*) FROM farm WHERE phone IS NOT NULL").fetchone()[0]
    metas = []
    for r in rows:
        try:
            metas.append(_json.loads(r[2]) if r[2] else {})
        except ValueError:
            metas.append({})
    n = len(metas)
    intents = Counter(m.get("intent", "?") for m in metas)
    answered = Counter(m.get("answered_by", "?") for m in metas)
    understood = Counter(m.get("understood_by", "rules") for m in metas)
    knowledge = [m for m in metas if m.get("intent") in ("disease", "general")]
    abstained = sum(1 for m in knowledge if m.get("answered_by") == "abstain")
    web = sum(1 for m in knowledge if "google-search" in str(m.get("answered_by")))
    per_day = Counter(str(r[3])[:10] for r in rows)
    return {
        "days": days, "replies": n, "conversations": len({r[0] for r in rows}), "farmers": len({r[1] for r in rows}),
        "intents": dict(intents.most_common()), "answered_by": dict(answered.most_common()),
        "understood_by": dict(understood.most_common()),
        "knowledge_questions": len(knowledge), "abstain_rate": round(abstained / len(knowledge), 3) if knowledge else None,
        "web_rate": round(web / len(knowledge), 3) if knowledge else None,
        "photo_checks": sum(1 for m in metas if m.get("intent") == "photo"),
        "safety_blocks": sum(1 for m in metas if m.get("safety")),
        "per_day": dict(sorted(per_day.items())),
        "gemini": {"ready": text_llm.gemini_ready(), "model": text_llm.chat_model(), "budget": text_llm.BUDGET.status()},
        "adoption": {"farmers": farms, "profiles_with_place": profiles, "active_plans": {c: k for c, k in plans},
                     "animals": {sp: k for sp, k in animals}},
    }


# ---------------------------------------------------------------------------
# Farm activity (Plan / Grow / Sell / Livestock adoption) + live data-source health
# ---------------------------------------------------------------------------

def _data_sources(probe: bool) -> list[dict]:
    """Status of every external data source. probe=True runs one cheap request per free source (never Gemini)."""
    from src.farm_cycle import market, weather
    from src.zone2_cloud.gemini import text_llm
    out = []
    key_type = "own key" if market.api_key() else "public sample key (10 rows/request)" if market.sample_key() else "none"
    row = {"name": "Mandi prices", "provider": "data.gov.in · Agmarknet", "config": key_type, "status": "unknown", "detail": None}
    if probe:
        t0 = time.perf_counter()
        rows, meta = market.fetch_prices("wheat", None)
        row.update(status="ok" if meta.get("source") in ("live", "cache") else "degraded" if rows else "down",
                   detail=f"{meta.get('source')} · {len(rows)} wheat reports" + (f" of {meta['total_available']}" if meta.get("total_available") else ""),
                   ms=round((time.perf_counter() - t0) * 1000))
    out.append(row)
    row = {"name": "Weather", "provider": "Open-Meteo (free, no key)",
           "config": "photo-advice weather on" if os.environ.get("WEATHER_ENABLED", "false").lower() == "true" else "dashboard + Saathi only",
           "status": "unknown", "detail": None}
    if probe:
        t0 = time.perf_counter()
        w = weather.forecast("Agra, Uttar Pradesh")
        row.update(status="ok" if w.get("available") else "down", detail=f"{w.get('data_source')} · {len(w.get('days') or [])} days",
                   ms=round((time.perf_counter() - t0) * 1000))
    out.append(row)
    b = text_llm.BUDGET.status()
    out.append({"name": "Gemini (Saathi understanding and answers)", "provider": f"Google AI Studio · {text_llm.chat_model()}",
                "config": "key set" if text_llm.gemini_ready() else "off — offline rules + knowledge base",
                "status": "ok" if text_llm.gemini_ready() else "off",
                "detail": f"{b['used_today']}/{b['rpd']} requests today · cap {b['rpm']}/min"
                          + (f" · {b['search_today']}/{b['search_rpd']} web searches" if b["search_rpd"] else " · knowledge-base answers (web search off)"),
                "ms": None})
    out.append({"name": "Database", "provider": "PostgreSQL" if engine.backend() == "postgres" else "SQLite file",
                "config": "pooled" if engine.backend() == "postgres" and os.environ.get("DB_POOL", "true") == "true" else "-",
                "status": "ok", "detail": None, "ms": None})
    return out


@router.get("/farm-activity")
def farm_activity(probe: bool = Query(False), _: str = Depends(current_admin)) -> dict:
    import json as _json

    from src.farm_cycle import catalog
    with engine.connect() as conn:
        farms = conn.execute("SELECT farm_id FROM farm").fetchall()
        prof = conn.execute("SELECT district, acres, irrigation, crops_json, animals_json FROM farm_profile").fetchall()
        plans = conn.execute("SELECT crop, status, area_acres FROM crop_plans").fetchall()
        animals = conn.execute("SELECT species FROM livestock").fetchall()
        events = conn.execute("SELECT COUNT(*) FROM animal_events").fetchone()[0]
        tasks_done = conn.execute("SELECT COUNT(*) FROM plan_task_done").fetchone()[0]
    names = {k: c["name"] for k, c in catalog.crops().items()}
    grown, irrigation = Counter(), Counter()
    complete, acres = 0, []
    for d, a, irr, crops_json, _animals in prof:
        crops = _json.loads(crops_json or "[]")
        grown.update(names.get(c, c) for c in crops)
        if irr:
            irrigation[irr] += 1
        if a:
            acres.append(float(a))
        if d and crops:
            complete += 1
    tracked = Counter(names.get(p[0], p[0]) for p in plans)
    return {
        "farmers": len(farms), "profiles": len(prof), "profiles_complete": complete,
        "avg_acres": round(sum(acres) / len(acres), 1) if acres else None,
        "irrigation": [{"label": k, "count": v} for k, v in irrigation.most_common()],
        "crops_grown": [{"label": k, "count": v} for k, v in grown.most_common(10)],
        "plans": {"total": len(plans), "active": sum(1 for p in plans if p[1] == "active"),
                  "harvested": sum(1 for p in plans if p[1] == "harvested"), "tasks_done": tasks_done,
                  "acres": round(sum(float(p[2] or 0) for p in plans), 1)},
        "crops_tracked": [{"label": k, "count": v} for k, v in tracked.most_common(10)],
        "animals": {"total": len(animals), "care_events": events,
                    "by_species": [{"label": k, "count": v} for k, v in Counter(a[0] for a in animals).most_common()]},
        "data_sources": _data_sources(probe),
    }
