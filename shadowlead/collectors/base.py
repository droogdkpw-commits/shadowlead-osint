"""Collector interface for pluggable lead providers."""

from __future__ import annotations

from abc import ABC, abstractmethod

from shadowlead.models import Lead


class Collector(ABC):
    """A pluggable source of business leads.

    Implementations must be async and return a list of :class:`Lead`.
    """

    name: str = "base"

    @abstractmethod
    async def collect(self, niche: str, city: str, limit: int) -> list[Lead]:
        """Collect up to ``limit`` leads for ``niche`` and ``city``."""
        raise NotImplementedError
