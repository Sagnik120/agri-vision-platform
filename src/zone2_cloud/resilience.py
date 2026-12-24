"""
resilience.py — retries with jittered exponential backoff + a circuit breaker for cloud calls.

Why a circuit breaker: in the field the failure mode is not "the LLM errors once", it is "the village has no
uplink for an hour". Without a breaker every diagnosis waits for the full LLM timeout (tens of seconds)
before falling back to the offline answer. After `failure_threshold` consecutive failures the breaker
OPENS and cloud calls are skipped instantly for `cooldown_s`; then one HALF-OPEN probe is let through and
a success closes it again. Offline answers therefore stay fast while the network is down.

Retries only cover *transient* errors (timeouts, 429, 5xx); a 4xx such as a bad API key fails immediately.
"""

from __future__ import annotations

import os
import random
import threading
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")

_TRANSIENT_MARKERS = ("timeout", "timed out", "429", "500", "502", "503", "504", "unavailable",
                      "resource_exhausted", "deadline", "connection reset", "temporarily", "overloaded")


class CircuitOpenError(RuntimeError):
    """Raised instead of calling the cloud while the breaker is open."""


def is_transient(err: BaseException) -> bool:
    if isinstance(err, (TimeoutError, ConnectionError)):
        return True
    msg = f"{type(err).__name__} {err}".lower()
    return any(m in msg for m in _TRANSIENT_MARKERS)


def is_quota(err: BaseException) -> bool:
    """A rate/quota limit (429 RESOURCE_EXHAUSTED). Retrying it only burns more of the free-tier quota."""
    msg = f"{type(err).__name__} {err}".lower()
    return "resource_exhausted" in msg or "429" in msg or "quota" in msg


def retry_with_backoff(fn: Callable[[], T], attempts: int = 3, base_s: float = 0.5, max_s: float = 4.0,
                       sleep: Callable[[float], None] = time.sleep, retry_quota: bool = True) -> T:
    last: BaseException | None = None
    for i in range(attempts):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            last = e
            if i == attempts - 1 or not is_transient(e) or (not retry_quota and is_quota(e)):
                raise
            sleep(min(max_s, base_s * (2 ** i)) * (0.5 + random.random() / 2))  # full jitter-ish
    raise last  # pragma: no cover


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 3, cooldown_s: float = 60.0, clock=time.monotonic):
        self.failure_threshold, self.cooldown_s, self._clock = failure_threshold, cooldown_s, clock
        self._failures = 0
        self._opened_at: float | None = None
        self._lock = threading.Lock()

    @property
    def state(self) -> str:
        with self._lock:
            return self._state()

    def _state(self) -> str:
        if self._opened_at is None:
            return "closed"
        return "half_open" if self._clock() - self._opened_at >= self.cooldown_s else "open"

    def call(self, fn: Callable[[], T]) -> T:
        with self._lock:
            if self._state() == "open":
                raise CircuitOpenError("cloud advisory circuit is open (recent failures); using offline fallback")
        try:
            result = fn()
        except Exception:
            with self._lock:
                self._failures += 1
                if self._failures >= self.failure_threshold or self._opened_at is not None:
                    self._opened_at = self._clock()  # (re)open; a failed half-open probe restarts the cooldown
            raise
        with self._lock:
            self._failures, self._opened_at = 0, None
        return result

    def reset(self) -> None:
        with self._lock:
            self._failures, self._opened_at = 0, None


CLOUD_BREAKER = CircuitBreaker(
    failure_threshold=int(os.environ.get("CLOUD_BREAKER_FAILURES", "3")),
    cooldown_s=float(os.environ.get("CLOUD_BREAKER_COOLDOWN_S", "60")),
)
