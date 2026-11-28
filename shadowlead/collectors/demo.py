"""Offline sample provider — the guaranteed demo path (no network required).

Loads bundled realistic sample companies from ``sample_data/leads_demo.json``
so the whole pipeline can be demonstrated end-to-end with zero network access.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

from shadowlead.collectors.base import Collector
from shadowlead.models import Lead

# Repo layout: shadowlead/collectors/demo.py -> repo-root/sample_data/leads_demo.json
_DEFAULT_PATH = (
    Path(__file__).resolve().parent.parent.parent / "sample_data" / "leads_demo.json"
)


class DemoCollector(Collector):
    """Reads a bundled JSON file and filters it by niche/city (case-insensitive)."""

    name = "demo"

    def __init__(self, path: str | Path | None = None) -> None:
        self._path = Path(path) if path else Path(
            os.environ.get("SHADOWLEAD_SAMPLE_DATA", str(_DEFAULT_PATH))
        )

    def _load(self) -> list[Lead]:
        with self._path.open("r", encoding="utf-8") as fh:
            raw = json.load(fh)

        leads: list[Lead] = []
        for item in raw:
            leads.append(
                Lead(
                    name=str(item.get("name", "")).strip(),
                    city=str(item.get("city", "")).strip(),
                    niche=str(item.get("niche", "")).strip(),
                    site=str(item.get("site", "")).strip(),
                    phone=str(item.get("phone", "")).strip(),
                    extra=item.get("extra", {}) or {},
                )
            )
        return leads

    async def collect(self, niche: str, city: str, limit: int) -> list[Lead]:
        """Return up to ``limit`` demo leads matching ``niche`` and ``city``."""
        leads = self._load()

        if niche:
            needle = niche.lower()
            leads = [lead for lead in leads if needle in lead.niche.lower()]
        if city:
            needle = city.lower()
            leads = [lead for lead in leads if needle in lead.city.lower()]

        return leads[:limit]
