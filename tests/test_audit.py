"""Tests for the async site auditor, using mocked responses (no real network)."""

from __future__ import annotations

import asyncio

import aiohttp

from shadowlead.auditors import site_audit
from shadowlead.auditors.signals import detect_tech_signals, is_modern
from shadowlead.config import Settings

# Fast settings for tests: a single attempt, no retry sleep.
FAST = Settings(retries=1, retry_backoff=0.0)


class FakeResponse:
    def __init__(self, status: int, html: str) -> None:
        self.status = status
        self._html = html

    async def text(self, **kwargs) -> str:
        return self._html

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class FakeSession:
    """A session whose ``get`` returns a canned response."""

    def __init__(self, status: int, html: str) -> None:
        self._response = FakeResponse(status, html)

    def get(self, url, **kwargs):
        return self._response

    async def close(self) -> None:
        return None


class BrokenSession:
    """A session whose ``get`` always raises a network error."""

    def get(self, url, **kwargs):
        raise aiohttp.ClientError("connection refused")

    async def close(self) -> None:
        return None


def test_normalize_url_adds_scheme() -> None:
    assert site_audit.normalize_url("example.com") == "http://example.com"
    assert site_audit.normalize_url("https://example.com") == "https://example.com"


def test_normalize_url_rejects_garbage() -> None:
    assert site_audit.normalize_url("") is None
    assert site_audit.normalize_url("not a url at all") is None


def test_detect_tech_signals() -> None:
    html = (
        '<!DOCTYPE html><html><head><table><marquee>x</marquee></table>'
        '<script src="//code.jquery.com/jquery-1.11.0.min.js"></script>'
        '<a href="http://old.example.com">x</a></head></html>'
    )
    signals = detect_tech_signals(html)
    assert "table-layout" in signals
    assert "marquee" in signals
    assert "jquery-1.x" in signals
    assert "http-links" in signals
    assert "no-og-tags" in signals


def test_is_modern() -> None:
    assert is_modern("<html></html>", has_ssl=True, is_responsive=True, tech_signals=[]) is True
    assert is_modern("<html></html>", has_ssl=False, is_responsive=True, tech_signals=[]) is False
    assert is_modern("<html></html>", has_ssl=True, is_responsive=True, tech_signals=["table-layout"]) is False


def test_audit_modern_site() -> None:
    html = '<html><head><meta name="viewport" content="width=device-width"></head><body></body></html>'
    aud = asyncio.run(site_audit.audit("https://ok.example.com", FAST, FakeSession(200, html)))
    assert aud.reachable is True
    assert aud.status_code == 200
    assert aud.has_ssl is True
    assert aud.is_responsive is True
    assert aud.is_modern is True


def test_audit_flags_outdated_site() -> None:
    html = '<html><head><table><marquee>legacy</marquee></table></head><body></body></html>'
    aud = asyncio.run(site_audit.audit("http://old.example.com", FAST, FakeSession(200, html)))
    assert aud.reachable is True
    assert aud.has_ssl is False
    assert aud.is_responsive is False
    assert aud.is_modern is False
    assert any("table-layout" in s or "marquee" in s for s in aud.tech_signals)


def test_audit_marks_unreachable_site() -> None:
    aud = asyncio.run(site_audit.audit("http://down.example.com", FAST, BrokenSession()))
    assert aud.reachable is False
    assert aud.error


def test_audit_rejects_invalid_url() -> None:
    aud = asyncio.run(site_audit.audit("", FAST, FakeSession(200, "<html></html>")))
    assert aud.reachable is False
