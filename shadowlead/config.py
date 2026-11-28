"""Configuration, defaults, timeouts and rate limits for ShadowLead-OSINT."""

from __future__ import annotations

import os
from dataclasses import dataclass

# --- Brand constants (verbatim) ---------------------------------------------
BRAND = "DROOG.DIGITAL"
PORTFOLIO_URL = "https://droogdkpw-commits.github.io/my-portfolio/?v=20261128_1557"
GITHUB_OWNER = "droogdkpw-commits"
TELEGRAM = "@BotAgent333pomogy_bot"
TELEGRAM_URL = "https://t.me/BotAgent333pomogy_bot"
EMAIL = "taknadavlad@gmail.com"

# --- UI palette (verbatim) --------------------------------------------------
PALETTE = {
    "bg": "#030305",
    "neon_green": "#00ff9d",
    "magenta": "#ff2ec4",
    "cyan": "#00e5ff",
    "amber": "#ffb300",
    "danger": "#ff3355",
}


@dataclass(frozen=True)
class Settings:
    """Runtime settings.

    Every value can be overridden at runtime through ``SHADOWLEAD_*``
    environment variables (see :func:`load_settings`).
    """

    # Network timeouts (seconds)
    connect_timeout: float = 5.0
    total_timeout: float = 12.0

    # Concurrency & retries
    workers: int = 10
    max_workers: int = 25
    retries: int = 2
    retry_backoff: float = 1.0

    # Rate limiting for the OPT-IN real collector (requests per second)
    rate_limit_rps: float = 0.5

    # Scoring
    slow_load_ms: float = 3000.0
    hot_threshold: int = 70

    # HTTP identity — public, respectful crawler-style user agent
    user_agent: str = (
        "ShadowLead-OSINT/1.0 (+https://droogdkpw-commits.github.io/my-portfolio/"
        "?v=20261128_1557; responsible-use)"
    )


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _load_dotenv() -> None:
    """Best-effort load of a local ``.env`` file (python-dotenv)."""
    try:
        from dotenv import load_dotenv  # type: ignore

        load_dotenv()
    except Exception:  # noqa: BLE001 - dotenv is optional at runtime
        pass


def load_settings(workers: int | None = None) -> Settings:
    """Build :class:`Settings`, applying env overrides and clamping concurrency."""
    _load_dotenv()
    base = Settings()

    max_workers = _env_int("SHADOWLEAD_MAX_WORKERS", base.max_workers)
    concurrency = workers if workers is not None else _env_int("SHADOWLEAD_WORKERS", base.workers)
    concurrency = max(1, min(concurrency, max_workers))

    return Settings(
        connect_timeout=_env_float("SHADOWLEAD_CONNECT_TIMEOUT", base.connect_timeout),
        total_timeout=_env_float("SHADOWLEAD_TOTAL_TIMEOUT", base.total_timeout),
        workers=concurrency,
        max_workers=max_workers,
        retries=max(0, _env_int("SHADOWLEAD_RETRIES", base.retries)),
        retry_backoff=_env_float("SHADOWLEAD_RETRY_BACKOFF", base.retry_backoff),
        rate_limit_rps=_env_float("SHADOWLEAD_RATE_LIMIT_RPS", base.rate_limit_rps),
        slow_load_ms=_env_float("SHADOWLEAD_SLOW_LOAD_MS", base.slow_load_ms),
        hot_threshold=_env_int("SHADOWLEAD_HOT_THRESHOLD", base.hot_threshold),
        user_agent=os.environ.get("SHADOWLEAD_USER_AGENT", base.user_agent),
    )
