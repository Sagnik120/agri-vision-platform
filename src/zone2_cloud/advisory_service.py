"""
advisory_service.py — Zone 2 entry point for cloud advisories.

1. Input guardrails: farmer text is sanitised (PII redaction, prompt-injection defusing, length cap).
2. Adds cloud-only weather context (graceful: None on any failure / disabled).
3. Dispatches to the configured backend (ADVISORY_BACKEND), through a circuit breaker:
     gemini    (default) -> call_gemini()  (itself mock when GEMINI_ENABLED=false)
     local_llm           -> LocalLLMClient (retry w/ backoff), falling back to call_gemini() on error
     mock                -> MockGeminiClient path regardless of GEMINI_ENABLED
   When the breaker is open (cloud down) the SAFE_FALLBACK is returned instantly; the caller then
   serves the verified offline KB advice.
4. Output guardrails (guardrails.apply_output_guardrails): schema repair, citation scrubbing, dosage
   redaction, ungrounded abstention, reportable-disease escalation.
5. Attaches trailing debug keys: `_citation_check`, `_backend`, `_weather_used`, `_guardrails`,
   `_input_guardrails`, `_latency_ms`.
"""

from __future__ import annotations

import copy
import logging
import os
import time

from src.zone2_cloud import guardrails
from src.zone2_cloud.context.weather_client import get_weather
from src.zone2_cloud.gemini import gemini_client
from src.zone2_cloud.gemini.validator import validate_advisory, verify_citations
from src.zone2_cloud.resilience import CLOUD_BREAKER, CircuitOpenError, retry_with_backoff

logger = logging.getLogger(__name__)

SAFE_FALLBACK = {
    "diagnosis": {"condition": "unknown", "certainty": "insufficient_evidence"},
    "advisory": {"summary": "Error generating advisory.", "actions": ["Consult an expert locally."],
                 "warning": "Advisory service unavailable or malformed response."},
    "expert_consultation_recommended": True,
    "cited_knowledge": [],
}


def selected_backend() -> str:
    return os.environ.get("ADVISORY_BACKEND", "gemini").lower()


def _call_local_llm(payload: dict) -> dict:
    from src.zone2_cloud.llm.local_llm_client import LocalLLMClient

    client = LocalLLMClient()
    parsed = retry_with_backoff(lambda: client.generate(payload), attempts=2)
    if not isinstance(parsed, dict) or "advisory" not in parsed:
        raise ValueError("local LLM returned a response without 'advisory'")
    snippets = payload.get("retrieved_knowledge", [])
    snippets = [snippets] if isinstance(snippets, str) else snippets
    ok, reasons = validate_advisory(parsed, snippets, payload)
    if not ok:
        logger.warning("Advisory validation failed: %s", reasons)  # internal; not shown to the farmer
    return parsed


def _is_error_result(result: dict) -> bool:
    adv = (result or {}).get("advisory") or {}
    return str(adv.get("summary", "")).startswith("Error generating advisory")


def _dispatch(payload: dict) -> tuple[dict, str]:
    backend = selected_backend()
    if backend == "local_llm":
        try:
            return _call_local_llm(payload), "local_llm"
        except Exception as e:  # noqa: BLE001 - Gemini/mock stays the fallback
            logger.warning("Local LLM backend failed (%s); falling back to Gemini/mock.", type(e).__name__)
            return gemini_client.call_gemini(payload), "gemini_fallback"
    if backend == "mock":
        prev = os.environ.get("GEMINI_ENABLED")
        os.environ["GEMINI_ENABLED"] = "false"
        try:
            return gemini_client.call_gemini(payload), "mock"
        finally:
            if prev is None:
                os.environ.pop("GEMINI_ENABLED", None)
            else:
                os.environ["GEMINI_ENABLED"] = prev
    return gemini_client.call_gemini(payload), "gemini"


def generate_advisory(payload: dict) -> dict:
    t0 = time.perf_counter()
    payload = dict(payload)
    safe_text, input_report = guardrails.sanitize_farmer_text(payload.get("farmer_text"))
    payload["farmer_text"] = safe_text
    retrieval = payload.pop("_retrieval", None)
    if payload.get("weather") is None:
        payload["weather"] = get_weather(payload.get("region"))

    def _guarded_call() -> tuple[dict, str]:
        res, used_backend = _dispatch(payload)
        if _is_error_result(res):
            # call_gemini swallows errors into an error-shaped dict; count it as a breaker failure.
            raise RuntimeError("cloud advisory failed")
        return res, used_backend

    try:
        result, used = CLOUD_BREAKER.call(_guarded_call)
    except CircuitOpenError:
        result, used = copy.deepcopy(SAFE_FALLBACK), "circuit_open"
    except Exception:  # noqa: BLE001 - the error-shaped result is the fallback
        result, used = copy.deepcopy(SAFE_FALLBACK), "cloud_error"

    result = result or copy.deepcopy(SAFE_FALLBACK)
    failed = used in ("circuit_open", "cloud_error")
    if not failed:
        result = guardrails.apply_output_guardrails(result, payload, retrieval)
    result["_citation_check"] = verify_citations(result, payload)
    if used in ("gemini", "gemini_fallback", "mock") and os.environ.get("GEMINI_ENABLED", "false").lower() != "true":
        used = f"{used}(MOCK-client)"
    result["_backend"] = used
    result["_weather_used"] = payload.get("weather")
    result["_input_guardrails"] = input_report
    result["_latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return result
