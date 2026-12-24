"""Runtime settings for the API, read once from the environment (.env is loaded in main)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _flag(name: str, default: str) -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    # HMAC secret for session tokens. The default is for local demos only.
    secret_key: str = field(default_factory=lambda: os.environ.get("AGRIVISION_API_SECRET", "agrivision-dev-secret-change-me"))
    token_ttl_seconds: int = field(default_factory=lambda: int(os.environ.get("AGRIVISION_TOKEN_TTL", str(7 * 24 * 3600))))
    # DEMO: the OTP is returned in the API response so the web UI can show it on screen.
    demo_otp: bool = field(default_factory=lambda: _flag("AGRIVISION_DEMO_OTP", "true"))
    otp_ttl_seconds: int = 300
    cors_origins: tuple[str, ...] = field(default_factory=lambda: tuple(
        o.strip() for o in os.environ.get(
            "AGRIVISION_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
        ).split(",") if o.strip()
    ))
    # Also allow any page served from this machine / the local network / a Cloudflare quick tunnel,
    # so the app works when opened via the LAN IP or a demo tunnel without editing CORS each time.
    cors_origin_regex: str = field(default_factory=lambda: os.environ.get(
        "AGRIVISION_CORS_ORIGIN_REGEX",
        r"^https?://(localhost|127\.0\.0\.1|0\.0\.0\.0|10(\.\d+){3}|192\.168(\.\d+){2}|172\.(1[6-9]|2\d|3[01])(\.\d+){2})(:\d+)?$"
        r"|^https://[a-z0-9-]+\.trycloudflare\.com$",
    ))
    expert_mode: str = field(default_factory=lambda: os.environ.get("AGRIVISION_EXPERT_MODE", "auto"))
    voice_enabled: bool = field(default_factory=lambda: _flag("VOICE_INPUT_ENABLED", "false"))
    # Admin portal login. The default password is for local demos only — set ADMIN_PASSWORD when deploying.
    admin_username: str = field(default_factory=lambda: os.environ.get("ADMIN_USERNAME", "admin"))
    admin_password: str = field(default_factory=lambda: os.environ.get("ADMIN_PASSWORD", "agrivision-admin"))
    admin_token_ttl_seconds: int = 12 * 3600
    upload_dir: Path = field(default_factory=lambda: Path(
        os.environ.get("AGRIVISION_UPLOAD_DIR") or PROJECT_ROOT / "var" / "uploads"))
    max_upload_bytes: int = 10 * 1024 * 1024


settings = Settings()


_DEFAULT_SECRET = "agrivision-dev-secret-change-me"
_DEFAULT_ADMIN_PASSWORD = "agrivision-admin"


def is_production() -> bool:
    return os.environ.get("AGRIVISION_ENV", "development").strip().lower() in ("prod", "production")


def unsafe_production_settings(s: Settings | None = None) -> list[str]:
    """Settings that are fine for a laptop demo but must never reach production. Empty list = safe."""
    if not is_production():
        return []
    s = s or settings
    problems = []
    if s.secret_key == _DEFAULT_SECRET or len(s.secret_key) < 32 or "change-me" in s.secret_key:
        problems.append("AGRIVISION_API_SECRET must be set to a random value of 32+ characters")
    if s.admin_password == _DEFAULT_ADMIN_PASSWORD or len(s.admin_password) < 12:
        problems.append("ADMIN_PASSWORD must be changed (12+ characters)")
    if os.environ.get("AGRIVISION_DEMO_LOGIN", "true").strip().lower() in ("1", "true", "yes", "on"):
        problems.append("AGRIVISION_DEMO_LOGIN must be false (one-tap demo farmer/admin logins)")
    if s.demo_otp:
        problems.append("AGRIVISION_DEMO_OTP must be false (OTP codes would be returned to the client)")
    return problems
