"""Tiny stdlib HTTP GET-JSON with a file cache, so features keep working offline (stale-but-labelled data)."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

log = logging.getLogger("agrivision.http")
CACHE_DIR = Path(os.environ.get("AGRIVISION_HTTP_CACHE") or Path(__file__).resolve().parents[2] / "var" / "http_cache")
USER_AGENT = "agrivision-platform/1.0 (open-source farmer assistant)"


def get_json(url: str, params: dict, ttl_s: float, timeout_s: float = 8.0, cache_key_extra: str = "") -> tuple[dict | list | None, dict]:
    """Return (data, meta). meta = {source: live|cache|stale_cache|unavailable, age_s}.

    Secrets in params (api-key) are excluded from the cache key file name and never logged.
    """
    safe = {k: v for k, v in params.items() if "key" not in k.lower()}
    key = hashlib.sha256((url + json.dumps(safe, sort_keys=True) + cache_key_extra).encode()).hexdigest()[:24]
    path = CACHE_DIR / f"{key}.json"
    cached = None
    if path.exists():
        try:
            cached = json.loads(path.read_text())
        except ValueError:
            cached = None
    now = time.time()
    if cached and now - cached["t"] < ttl_s:
        return cached["data"], {"source": "cache", "age_s": round(now - cached["t"])}
    try:
        req = urllib.request.Request(f"{url}?{urllib.parse.urlencode(params, doseq=True)}", headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            data = json.loads(r.read().decode("utf-8"))
        if isinstance(data, dict) and data.get("error"):  # e.g. {"error": "Rate limit exceeded"}: a failure, never cache it
            raise RuntimeError(str(data["error"])[:80])
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"t": now, "data": data}))
        return data, {"source": "live", "age_s": 0}
    except Exception as e:  # noqa: BLE001 - network is optional
        log.info("GET %s failed (%s)", url, type(e).__name__)
        if cached:
            return cached["data"], {"source": "stale_cache", "age_s": round(now - cached["t"])}
        return None, {"source": "unavailable", "age_s": None}
