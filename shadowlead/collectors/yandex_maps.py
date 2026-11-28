"""OPT-IN real collector (best-effort) for Yandex Maps / public search.

=============================================================================
!!  RESPONSIBLE USE / COMPLIANCE — READ BEFORE ENABLING  !!
-----------------------------------------------------------------------------
This module is a *best-effort reference implementation* that fetches a public
search page and parses company names + site links out of the returned HTML.
It is DISABLED BY DEFAULT: the CLI ships with the offline demo provider, and
this collector must be explicitly opted into (``--collector yandex_maps``).

Before enabling it you MUST:

  1. Read and accept the source site's Terms of Service and privacy policy.
  2. Check the source's robots.txt (e.g. https://yandex.ru/robots.txt) and
     honour every Disallow rule relevant to your use case.
  3. Use only PUBLIC data. Never attempt to bypass CAPTCHAs, rate limits,
     login walls, or bot detection — that is outside the scope of this
     project and is not supported.
  4. Never collect personal data or the contact details of private individuals.
  5. Keep the request rate low (see Settings.rate_limit_rps) and cache results;
     do not hammer the source.

Compliance is YOUR responsibility. The authors provide no warranty and no
endorsement of scraping any particular source. The demo provider is the
guaranteed, fully-offline path.
=============================================================================
"""

from __future__ import annotations

import asyncio
import re
from urllib.parse import quote_plus

import aiohttp

from shadowlead.collectors.base import Collector
from shadowlead.config import Settings
from shadowlead.models import Lead

_SEARCH_URL = "https://yandex.ru/search/?text={query}"

# Anchor tag with an absolute http(s) href and non-empty inner text.
_ANCHOR_RE = re.compile(
    r'<a\s[^>]*href="(https?://[^"]+)"[^>]*>(.*?)</a>', re.I | re.S
)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")

# Yandex-owned hosts that should never be treated as a client's own site.
_INTERNAL = ("yandex.ru", "yandex.com", "yandex.net", "yastatic.net")


class YandexMapsCollector(Collector):
    """Best-effort public-search scraper. Opt-in only — see module docstring."""

    name = "yandex_maps"

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @staticmethod
    def _is_internal(href: str) -> bool:
        return any(marker in href for marker in _INTERNAL)

    @staticmethod
    def _clean(text: str) -> str:
        return _WS_RE.sub(" ", _TAG_RE.sub("", text)).strip()

    def _parse(self, html: str, niche: str, city: str) -> list[Lead]:
        leads: list[Lead] = []
        for match in _ANCHOR_RE.finditer(html):
            href = match.group(1)
            if self._is_internal(href):
                continue
            name = self._clean(match.group(2))
            if len(name) < 2:
                continue
            leads.append(
                Lead(name=name[:120], city=city, niche=niche, site=href, extra={"source": self.name})
            )
        return leads

    async def collect(self, niche: str, city: str, limit: int) -> list[Lead]:
        query = f"{niche} {city}".strip()
        if not query:
            return []

        results: list[Lead] = []
        seen: set[tuple[str, str]] = set()
        timeout = aiohttp.ClientTimeout(
            total=self.settings.total_timeout, connect=self.settings.connect_timeout
        )
        headers = {"User-Agent": self.settings.user_agent}

        async with aiohttp.ClientSession(headers=headers) as session:
            url = _SEARCH_URL.format(query=quote_plus(query))
            # Respect the configured rate limit before each request.
            await asyncio.sleep(1.0 / max(0.1, self.settings.rate_limit_rps))

            try:
                async with session.get(url, timeout=timeout) as resp:
                    resp.raise_for_status()
                    html = await resp.text(errors="replace")
            except (aiohttp.ClientError, asyncio.TimeoutError):
                # Best-effort: a transient failure yields an empty result set.
                return []

            for lead in self._parse(html, niche, city):
                key = (lead.name.lower(), lead.site.lower())
                if key in seen:
                    continue
                seen.add(key)
                results.append(lead)
                if len(results) >= limit:
                    break

        return results[:limit]
