"""Core data models for ShadowLead-OSINT."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Lead:
    """A business lead discovered by a collector."""

    name: str
    city: str = ""
    niche: str = ""
    site: str = ""
    phone: str = ""
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class SiteAudit:
    """Result of an async audit of a lead's website."""

    url: str
    status_code: int | None = None
    load_time_ms: float | None = None
    has_ssl: bool = False
    is_responsive: bool = False
    is_modern: bool = False
    tech_signals: list[str] = field(default_factory=list)
    reachable: bool = False
    error: str = ""

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class Score:
    """Vulnerability score (0-100; higher = more urgently needs a new site)."""

    value: int
    hot: bool
    reason: str

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class Result:
    """A lead combined with its audit and score — one pipeline row."""

    lead: Lead
    audit: SiteAudit
    score: Score

    def as_dict(self) -> dict:
        return {
            "lead": self.lead.as_dict(),
            "audit": self.audit.as_dict(),
            "score": self.score.as_dict(),
        }
