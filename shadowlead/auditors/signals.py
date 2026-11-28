"""Heuristics for detecting an "outdated design" from raw HTML.

Pure functions only — no I/O, no async — so they are trivially testable.
"""

from __future__ import annotations

import re

_LEGACY_DOCTYPE = re.compile(
    r"<!doctype\s+html\s+public[^>]*(html\s*4|xhtml\s*1\.0|xhtml\s*1\.1)", re.I
)
_JQUERY_1X = re.compile(r"jquery[^\"']{0,40}1\.\d+", re.I)
_TABLE = re.compile(r"<table[\s>]", re.I)
_MARQUEE = re.compile(r"<marquee[\s>]", re.I)
_FONT_TAG = re.compile(r"<font[\s>]", re.I)
_FLASH = re.compile(r"\.swf([\"'?]|$)", re.I)
_OG_TAGS = re.compile(r"<meta[^>]+property=[\"']og:", re.I)
_HTTP_LINKS = re.compile(r"(?:href|src)\s*=\s*[\"']http://", re.I)

# Signals that actually make a site look outdated (excludes SEO-only signals).
OUTDATED_SIGNALS: frozenset[str] = frozenset(
    {
        "legacy-doctype",
        "jquery-1.x",
        "table-layout",
        "marquee",
        "font-tag",
        "flash",
        "http-links",
    }
)


def detect_tech_signals(html: str, url: str = "") -> list[str]:
    """Return a list of machine-readable technology signals found in ``html``."""
    if not html:
        return ["no-content"]

    lowered = html.lower()
    signals: list[str] = []

    if _LEGACY_DOCTYPE.search(lowered):
        signals.append("legacy-doctype")
    if _JQUERY_1X.search(lowered):
        signals.append("jquery-1.x")
    if _TABLE.search(lowered):
        signals.append("table-layout")
    if _MARQUEE.search(lowered):
        signals.append("marquee")
    if _FONT_TAG.search(lowered):
        signals.append("font-tag")
    if _FLASH.search(lowered):
        signals.append("flash")
    if _HTTP_LINKS.search(lowered):
        signals.append("http-links")
    if not _OG_TAGS.search(lowered):
        signals.append("no-og-tags")

    return signals


def is_modern(
    html: str,
    has_ssl: bool = False,
    is_responsive: bool = False,
    tech_signals: list[str] | None = None,
) -> bool:
    """Heuristic: a site looks modern if HTTPS + responsive + no outdated signals."""
    outdated = set(tech_signals or []) & OUTDATED_SIGNALS
    return bool(has_ssl and is_responsive and not outdated)
