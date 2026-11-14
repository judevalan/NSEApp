"""Central configuration for NSEApp.

Every deployment variable is read here, once, with a safe default. Precedence is
process environment > local ``.env`` file > built-in default. Importing this
module never raises when variables are unset, and the local ``.env`` file is
optional.

Secrets (``MONGODB_URI``, ``REDIS_URL``, ``INFLUXDB_TOKEN``) are never written to
logs; use :meth:`Settings.redacted` for anything that might be logged.

Reference: openspec/changes/deploy-webapp/specs/deployment-configuration/spec.md
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Optional

try:  # pragma: no cover - dotenv is a declared dependency
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None  # type: ignore[assignment]

# Repository root (this file lives at <root>/src/config.py)
REPO_ROOT = Path(__file__).resolve().parent.parent

# Load a local .env once, if present. Never required.
if load_dotenv is not None:
    load_dotenv(REPO_ROOT / ".env", override=False)

#: Values that mean "not configured".
_EMPTY = {"", "none", "null"}

#: Variables whose values must never be logged.
SECRET_VARS = ("MONGODB_URI", "REDIS_URL", "INFLUXDB_TOKEN")


def parse_origins(value: Optional[str]) -> list[str]:
    """Parse the ``CORS_ALLOWED_ORIGINS`` value into a list of origins.

    Comma-separated, whitespace-trimmed, empty entries dropped. An empty value
    yields ``[]`` (same-origin only) — never a wildcard. The literal ``*`` is
    preserved only when explicitly configured.
    """
    if not value:
        return []
    origins = [part.strip() for part in value.split(",")]
    return [o for o in origins if o]


def _as_bool(value: Optional[str], default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_int(value: Optional[str], default: int) -> int:
    if value is None or value.strip() == "":
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _clean(value: Optional[str]) -> str:
    """Return a trimmed string, treating sentinel empties as empty."""
    if value is None:
        return ""
    cleaned = value.strip()
    if cleaned.lower() in _EMPTY:
        return ""
    return cleaned


@dataclass(frozen=True)
class Settings:
    """Resolved, immutable application settings."""

    # Runtime
    mode: str = "live"
    host: str = "0.0.0.0"
    port: int = 8000

    # Web / origin
    cors_allowed_origins: list[str] = field(default_factory=list)
    public_base_url: str = ""
    static_dir: str = str(REPO_ROOT / "workspace" / "frontend" / "dist")

    # Data stores (all optional)
    mongodb_uri: str = ""
    redis_url: str = ""
    influxdb_url: str = ""
    influxdb_org: str = ""
    influxdb_bucket: str = ""
    influxdb_token: str = ""

    # Cache / jobs
    cache_ttl_seconds: int = 300
    metrics_polling_interval_minutes: int = 15

    # Build metadata (non-secret)
    app_version: str = "1.0.0"
    git_commit: str = ""
    build_time: str = ""

    # Readiness
    readiness_required_deps: list[str] = field(default_factory=list)

    # ---- helpers -------------------------------------------------------

    @property
    def allow_any_origin(self) -> bool:
        """True only when a wildcard was explicitly configured."""
        return "*" in self.cors_allowed_origins

    def store_configured(self, name: str) -> bool:
        """Whether an optional store has a connection setting."""
        mapping = {
            "mongodb": self.mongodb_uri,
            "redis": self.redis_url,
            "influxdb": self.influxdb_url,
        }
        return bool(mapping.get(name, ""))

    def build_metadata(self) -> dict[str, str]:
        """Non-secret build metadata, omitting unset fields."""
        meta: dict[str, str] = {"version": self.app_version}
        if self.git_commit:
            meta["commit"] = self.git_commit
        if self.build_time:
            meta["build_time"] = self.build_time
        return meta

    def redacted(self) -> dict[str, object]:
        """A log-safe view of the settings (no secret values)."""
        return {
            "mode": self.mode,
            "host": self.host,
            "port": self.port,
            "cors_allowed_origins": self.cors_allowed_origins,
            "public_base_url": self.public_base_url,
            "mongodb_uri": "<set>" if self.mongodb_uri else "",
            "redis_url": "<set>" if self.redis_url else "",
            "influxdb_url": self.influxdb_url,
            "influxdb_token": "<set>" if self.influxdb_token else "",
        }


def load_settings(env: Optional[dict[str, str]] = None) -> Settings:
    """Build a :class:`Settings` from an environment mapping.

    Args:
        env: Mapping to read from. Defaults to ``os.environ``. Passing a dict is
            the supported way to test precedence without mutating the process.
    """
    source = os.environ if env is None else env

    def get(key: str) -> Optional[str]:
        return source.get(key)

    return Settings(
        mode=(_clean(get("NSEAPP_MODE")) or "live").lower(),
        host=_clean(get("HOST")) or "0.0.0.0",
        port=_as_int(get("PORT"), 8000),
        cors_allowed_origins=parse_origins(get("CORS_ALLOWED_ORIGINS")),
        public_base_url=_clean(get("PUBLIC_BASE_URL")),
        static_dir=_clean(get("STATIC_DIR")) or str(
            REPO_ROOT / "workspace" / "frontend" / "dist"
        ),
        mongodb_uri=_clean(get("MONGODB_URI")),
        redis_url=_clean(get("REDIS_URL")),
        influxdb_url=_clean(get("INFLUXDB_URL")),
        influxdb_org=_clean(get("INFLUXDB_ORG")),
        influxdb_bucket=_clean(get("INFLUXDB_BUCKET")),
        influxdb_token=_clean(get("INFLUXDB_TOKEN")),
        cache_ttl_seconds=_as_int(get("CACHE_TTL_SECONDS"), 300),
        metrics_polling_interval_minutes=_as_int(
            get("METRICS_POLLING_INTERVAL_MINUTES"), 15
        ),
        app_version=_clean(get("APP_VERSION")) or "1.0.0",
        git_commit=_clean(get("GIT_COMMIT")),
        build_time=_clean(get("BUILD_TIME")),
        readiness_required_deps=parse_origins(get("READINESS_REQUIRED_DEPS")),
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Process-wide settings singleton."""
    return load_settings()
