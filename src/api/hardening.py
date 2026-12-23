"""
hardening.py — API security primitives (no external deps, unit-tested in tests/api/test_hardening.py).

* RateLimiter     — in-process sliding-window limiter + lockout. Used for PIN login (a 4-digit PIN has only
                    10k combinations, so unthrottled login is brute-forceable in minutes), OTP requests
                    (SMS-pumping / cost abuse once a real SMS provider is wired), admin login and diagnoses.
                    Trade-off: per-process state. Behind several workers use Redis; the interface stays the same.
* hash_pin/verify_pin — salted PBKDF2-HMAC-SHA256 (stdlib). Replaces the old unsalted sha256(pin), which is
                    reversible by a 10k-entry lookup table. Legacy hashes still verify and are upgraded on login.
* validate_image_bytes — magic-byte sniffing + full decode + pixel cap. The client's Content-Type header is
                    attacker-controlled; decompression bombs (tiny PNG, 50k x 50k pixels) are rejected.
"""

from __future__ import annotations

import io
import os
import threading
import time
from collections import deque

# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------


class RateLimiter:
    """Allow `limit` events per `window_s` per key. Over the limit -> blocked for `lockout_s`."""

    def __init__(self, limit: int, window_s: float, lockout_s: float | None = None, clock=time.monotonic):
        self.limit, self.window_s = limit, window_s
        self.lockout_s = lockout_s if lockout_s is not None else window_s
        self._clock = clock
        self._events: dict[str, deque] = {}
        self._locked_until: dict[str, float] = {}
        self._lock = threading.Lock()

    def retry_after(self, key: str) -> float:
        """Seconds until `key` may try again (0 = allowed now). Does not record an event."""
        now = self._clock()
        with self._lock:
            until = self._locked_until.get(key, 0.0)
            if until > now:
                return until - now
            q = self._events.get(key)
            if q:
                while q and q[0] <= now - self.window_s:
                    q.popleft()
                if len(q) >= self.limit:
                    return max(0.0, q[0] + self.window_s - now)
            return 0.0

    def hit(self, key: str) -> bool:
        """Record one event. Returns False (and starts the lockout) when the key is over its limit."""
        now = self._clock()
        with self._lock:
            if self._locked_until.get(key, 0.0) > now:
                return False
            q = self._events.setdefault(key, deque())
            while q and q[0] <= now - self.window_s:
                q.popleft()
            if len(q) >= self.limit:
                self._locked_until[key] = now + self.lockout_s
                return False
            q.append(now)
            if len(self._events) > 50_000:  # bound memory under a key-spraying attack
                self._gc(now)
            return True

    def reset(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)
            self._locked_until.pop(key, None)

    def clear(self) -> None:
        with self._lock:
            self._events.clear()
            self._locked_until.clear()

    def _gc(self, now: float) -> None:
        for k in [k for k, q in self._events.items() if not q or q[-1] <= now - self.window_s]:
            self._events.pop(k, None)


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


# Failed PIN logins: 5 per 15 min per phone (and 30 per IP), then a 15-minute lockout.
LOGIN_FAILS_PER_PHONE = RateLimiter(_env_int("AGRIVISION_LOGIN_MAX_FAILS", 5), 900, 900)
LOGIN_FAILS_PER_IP = RateLimiter(30, 900, 900)
OTP_REQUESTS = RateLimiter(3, 600, 600)          # per phone
OTP_REQUESTS_PER_IP = RateLimiter(20, 3600, 3600)
ADMIN_LOGIN_FAILS = RateLimiter(5, 900, 900)     # per IP
DIAGNOSES_PER_FARM = RateLimiter(_env_int("AGRIVISION_DIAGNOSES_PER_MIN", 20), 60, 60)

# Saathi chat: each message may call Gemini; the per-farm cap protects the shared free-tier budget.
SAATHI_PER_FARM = RateLimiter(_env_int("AGRIVISION_SAATHI_PER_MIN", 15), 60, 60)

ALL_LIMITERS = (LOGIN_FAILS_PER_PHONE, LOGIN_FAILS_PER_IP, OTP_REQUESTS, OTP_REQUESTS_PER_IP,
                ADMIN_LOGIN_FAILS, DIAGNOSES_PER_FARM, SAATHI_PER_FARM)


def reset_all_limiters() -> None:
    for lim in ALL_LIMITERS:
        lim.clear()


# PIN hashing lives with the DB layer (zone3); re-exported here for the API.
from src.zone3_memory.db.pin_hash import PIN_HASH_ITERATIONS, hash_pin, verify_pin  # noqa: E402,F401


# ---------------------------------------------------------------------------
# Upload validation
# ---------------------------------------------------------------------------

MAX_IMAGE_PIXELS = 40_000_000  # ~ 8000 x 5000; phone photos are 12-50 MP after resize on the client

_MAGIC = (
    (b"\xff\xd8\xff", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
)


def sniff_image_ext(data: bytes) -> str | None:
    for magic, ext in _MAGIC:
        if data.startswith(magic):
            return ext
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def validate_image_bytes(data: bytes, max_pixels: int = MAX_IMAGE_PIXELS) -> tuple[str | None, str | None]:
    """Returns (ext, None) for a real, decodable, sanely sized image, else (None, user-facing reason)."""
    ext = sniff_image_ext(data)
    if not ext:
        return None, "This file is not a JPG, PNG or WebP photo."
    from PIL import Image

    try:
        with Image.open(io.BytesIO(data)) as im:
            w, h = im.size
            if w * h > max_pixels:
                return None, "Photo resolution is too large. Please send a normal phone photo."
            im.verify()  # structure check
        with Image.open(io.BytesIO(data)) as im:
            im.load()     # full decode catches truncated files
    except Image.DecompressionBombError:
        return None, "Photo resolution is too large. Please send a normal phone photo."
    except Exception:  # noqa: BLE001 - any decoder failure means a broken upload
        return None, "The photo file is damaged or incomplete. Please take it again."
    return ext, None


def client_ip(request) -> str:
    """Peer address. X-Forwarded-For is honoured only when AGRIVISION_TRUST_PROXY=true (else it is spoofable)."""
    if os.environ.get("AGRIVISION_TRUST_PROXY", "false").lower() == "true":
        fwd = request.headers.get("x-forwarded-for")
        if fwd:
            return fwd.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
