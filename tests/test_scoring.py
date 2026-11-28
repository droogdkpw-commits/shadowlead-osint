"""Pure-logic tests for the vulnerability scoring."""

from __future__ import annotations

from shadowlead.auditors.scoring import score
from shadowlead.models import Lead, Score, SiteAudit


def make_lead(site: str = "http://x.example.com") -> Lead:
    return Lead(name="Тест ООО", city="Москва", niche="Строительство", site=site)


def make_audit(**kwargs) -> SiteAudit:
    base = dict(
        url="http://x.example.com",
        status_code=200,
        load_time_ms=500.0,
        has_ssl=False,
        is_responsive=False,
        is_modern=False,
        tech_signals=[],
        reachable=True,
        error="",
    )
    base.update(kwargs)
    return SiteAudit(**base)


def test_no_site_is_max_hot() -> None:
    result = score(make_lead(site=""), make_audit())
    assert result.value == 100
    assert result.hot is True
    assert "Нет сайта" in result.reason


def test_unreachable_site_is_hot() -> None:
    result = score(make_lead(), make_audit(reachable=False))
    assert result.value >= 90
    assert result.hot is True
    assert result.reason


def test_modern_site_scores_low() -> None:
    audit = make_audit(
        url="https://modern.example.com",
        has_ssl=True,
        is_responsive=True,
        is_modern=True,
        tech_signals=[],
    )
    result = score(make_lead(site="https://modern.example.com"), audit)
    assert result.value < 40
    assert result.hot is False


def test_outdated_http_site_scores_high() -> None:
    audit = make_audit(
        has_ssl=False,
        is_responsive=False,
        is_modern=False,
        load_time_ms=5200.0,
        tech_signals=["table-layout", "marquee", "jquery-1.x", "font-tag", "flash"],
    )
    result = score(make_lead(), audit)
    assert result.value >= 70
    assert result.hot is True
    assert result.reason


def test_score_is_bounded_0_100() -> None:
    audit = make_audit(
        has_ssl=False,
        is_responsive=False,
        is_modern=False,
        load_time_ms=99999.0,
        tech_signals=["legacy-doctype", "table-layout", "marquee", "jquery-1.x", "font-tag", "flash", "http-links"],
    )
    result = score(make_lead(), audit)
    assert 0 <= result.value <= 100


def test_return_type_is_score() -> None:
    result = score(make_lead(), make_audit())
    assert isinstance(result, Score)
    assert isinstance(result.value, int)
