"""Async site audit via aiohttp, with graceful failure handling and retries."""

from __future__ import annotations

import asyncio
import re
import time
from urllib.parse import urlparse

import aiohttp
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from shadowlead.auditors.signals import detect_tech_signals, is_modern
from shadowlead.config import Settings
from shadowlead.models import SiteAudit

_VIEWPORT_RE = re.compile(r'<meta[^>]+name=["\']viewport["\']', re.I)
_URL_RE = re.compile(r"^https?://", re.I)


def normalize_url(url: str) -> str | None:
    """Return a normalized http(s) URL, or ``None`` when the input is unusable."""
    if not url:
        return None
    url = url.strip()
    if not _URL_RE.match(url):
        url = "http://" + url
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return None
    netloc = parsed.netloc
    if not netloc or any(ch.isspace() for ch in netloc):
        return None
    return url


async def _fetch(
    url: str, settings: Settings, session: aiohttp.ClientSession
) -> tuple[int, float, str]:
    """Fetch a page and return ``(status_code, load_time_ms, html)``."""
    timeout = aiohttp.ClientTimeout(
        total=settings.total_timeout, connect=settings.connect_timeout
    )
    started = time.perf_counter()
    async with session.get(url, timeout=timeout, allow_redirects=True) as resp:
        status = resp.status
        html = await resp.text(errors="replace")
    # "load time" = time to fetch the full body (a close proxy for perceived speed).
    load_ms = (time.perf_counter() - started) * 1000.0
    return status, load_ms, html


def _build_audit(url: str, status: int, load_ms: float, html: str) -> SiteAudit:
    has_ssl = urlparse(url).scheme == "https"
    is_responsive = bool(_VIEWPORT_RE.search(html))
    tech_signals = detect_tech_signals(html, url)
    modern = is_modern(
        html,
        has_ssl=has_ssl,
        is_responsive=is_responsive,
        tech_signals=tech_signals,
    )
    return SiteAudit(
        url=url,
        status_code=status,
        load_time_ms=round(load_ms, 1),
        has_ssl=has_ssl,
        is_responsive=is_responsive,
        is_modern=modern,
        tech_signals=tech_signals,
        reachable=True,
    )


async def audit(
    url: str,
    settings: Settings,
    session: aiohttp.ClientSession | None = None,
) -> SiteAudit:
    """Audit a single site.

    Never raises: unreachable/timeout sites are marked as failed audits
    (``reachable=False``) instead of crashing the pipeline. Transient network
    errors are retried with tenacity (bounded by ``settings.retries``).
    """
    normalized = normalize_url(url)
    if normalized is None:
        return SiteAudit(url=url or "", reachable=False, error="Некорректный URL")

    owns_session = session is None
    if owns_session:
        session = aiohttp.ClientSession(headers={"User-Agent": settings.user_agent})

    try:
        retryer = AsyncRetrying(
            stop=stop_after_attempt(max(1, settings.retries)),
            wait=wait_exponential(
                multiplier=max(0.1, settings.retry_backoff), min=0.0, max=3.0
            ),
            retry=retry_if_exception_type((aiohttp.ClientError, asyncio.TimeoutError)),
            reraise=True,
        )
        status, load_ms, html = await retryer(_fetch, normalized, settings, session)
    except Exception as exc:  # noqa: BLE001 - graceful failure is the contract
        return SiteAudit(url=normalized, reachable=False, error=str(exc)[:240])
    finally:
        if owns_session:
            await session.close()

    return _build_audit(normalized, status, load_ms, html)
