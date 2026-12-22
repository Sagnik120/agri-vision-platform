"""Salted PBKDF2-HMAC-SHA256 PIN hashing (stdlib). Legacy sha256/plaintext rows verify and get upgraded."""

from __future__ import annotations

import hashlib
import hmac
import secrets


PIN_HASH_ITERATIONS = 200_000
_PREFIX = "pbkdf2_sha256"


def hash_pin(pin: str, iterations: int = PIN_HASH_ITERATIONS) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), iterations)
    return f"{_PREFIX}${iterations}${salt}${dk.hex()}"


def verify_pin(pin: str, stored: str | None) -> tuple[bool, bool]:
    """Returns (ok, needs_rehash). Accepts PBKDF2, legacy unsalted sha256 and legacy plaintext rows."""
    if not stored:
        return False, False
    if stored.startswith(_PREFIX + "$"):
        try:
            _, it, salt, digest = stored.split("$")
            dk = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salt), int(it))
        except ValueError:
            return False, False
        return hmac.compare_digest(dk.hex(), digest), int(it) < PIN_HASH_ITERATIONS
    legacy = hashlib.sha256(pin.encode()).hexdigest()
    if hmac.compare_digest(stored, legacy) or hmac.compare_digest(stored, pin):
        return True, True
    return False, False


