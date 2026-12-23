"""FastAPI application entry point. All routes are versioned under /api/v1."""

from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()  # before any zone module reads os.environ

from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

from src.api import translation  # noqa: E402
from src.api.config import settings, unsafe_production_settings  # noqa: E402
from src.api.routers import admin, assistant, auth, diagnoses, farm, farm_cycle, meta, saathi  # noqa: E402
from src.zone3_memory.db import engine, farm_memory  # noqa: E402

logger = logging.getLogger("agrivision")


def _warn_missing_experts() -> None:
    """The fine-tuned ONNX experts are gitignored; without them the generic zero-shot model runs."""
    try:
        from src.zone1_edge.moe import moe_expert

        for domain in ("crop", "livestock"):
            if not moe_expert.moe_enabled(domain, None):
                logger.warning(
                    "Fine-tuned %s experts not found in models_cache/moe - using the generic fallback "
                    "model (less accurate). Copy the trained ONNX files there to restore them.", domain)
    except Exception:  # noqa: BLE001 - only a startup hint
        pass


@asynccontextmanager
async def lifespan(_: FastAPI):
    problems = unsafe_production_settings()
    if problems:
        # Fail closed: a production deploy with demo secrets would let anyone forge sessions / log in as admin.
        raise RuntimeError("Refusing to start in production with unsafe settings: " + "; ".join(problems))
    farm_memory.init_db()
    logger.info("Database: %s", engine.describe())
    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    translation.warm_up()
    _warn_missing_experts()
    yield
    engine.close_pools()


app = FastAPI(
    title="Agri-Vision API",
    version="1.1.0",
    lifespan=lifespan,
    description="Offline-first crop & livestock diagnosis: edge CV + confidence gate, RAG-grounded cloud advisory.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "Retry-After"],
)

_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Resource-Policy": "cross-origin",  # photos are loaded by the web app on another origin
}


@app.middleware("http")
async def request_context(request: Request, call_next):
    """Request id (echoed or generated), latency header, security headers, one access-log line."""
    rid = request.headers.get("x-request-id", "")
    rid = rid if 0 < len(rid) <= 64 and rid.replace("-", "").isalnum() else uuid.uuid4().hex[:16]
    request.state.request_id = rid
    start = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = rid
    response.headers["Server-Timing"] = f"app;dur={ms:.1f}"
    for k, v in _SECURITY_HEADERS.items():
        response.headers.setdefault(k, v)
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    logger.info("%s %s %s %.1fms rid=%s", request.method, request.url.path, response.status_code, ms, rid)
    return response


def _error(request: Request, status_code: int, code: str, message, headers=None) -> JSONResponse:
    """One error schema everywhere. `detail` is kept for backwards compatibility with the web client."""
    rid = getattr(request.state, "request_id", None)
    text = message if isinstance(message, str) else "Invalid request."
    return JSONResponse(
        status_code=status_code,
        content={"detail": message, "error": {"code": code, "message": text, "request_id": rid}},
        headers=headers,
    )


_CODES = {400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found", 409: "conflict",
          413: "payload_too_large", 415: "unsupported_media_type", 422: "validation_error",
          429: "rate_limited", 503: "service_unavailable"}


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    return _error(request, exc.status_code, _CODES.get(exc.status_code, "error"), exc.detail,
                  getattr(exc, "headers", None))


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    errors = [{k: e.get(k) for k in ("loc", "msg", "type")} for e in exc.errors()]
    return _error(request, 422, "validation_error", errors)


@app.exception_handler(Exception)
async def unhandled_error(request: Request, exc: Exception):
    # Never leak stack traces / internals to clients; the request id ties the log line to the report.
    logger.exception("Unhandled error rid=%s", getattr(request.state, "request_id", None))
    return _error(request, 500, "internal_error", "Something went wrong. Please try again.")


for r in (meta.router, auth.router, farm.router, diagnoses.router, assistant.router, admin.router,
          farm_cycle.router, saathi.router):
    app.include_router(r, prefix="/api/v1")


@app.get("/", include_in_schema=False)
def root() -> dict:
    return {
        "service": "Agri-Vision API",
        "website": "http://localhost:3000",
        "docs": "/docs",
        "health": "/api/v1/health",
    }
