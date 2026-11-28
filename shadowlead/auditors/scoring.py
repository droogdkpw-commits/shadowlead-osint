"""Pure scoring: turn (lead, audit) into a 0-100 vulnerability score.

Higher = the business more urgently needs a new website. No I/O, no async.
"""

from __future__ import annotations

from shadowlead.auditors.signals import OUTDATED_SIGNALS
from shadowlead.models import Lead, Score, SiteAudit

# Weights (points) applied to a reachable-but-weak site.
W_NO_SSL = 25
W_SLOW = 20
W_NOT_RESPONSIVE = 20
W_OUTDATED_MAX = 20
W_OUTDATED_PER_SIGNAL = 4
W_NOT_MODERN = 10
BASE_OK = 5  # floor: the site at least loads


def score(lead: Lead, audit: SiteAudit) -> Score:
    """Compute the "уязвимость бизнеса" score for a lead + its audit."""
    site = (lead.site or "").strip()

    if not site:
        return Score(
            value=100,
            hot=True,
            reason="Нет сайта — бизнес не представлен онлайн",
        )

    if not audit.reachable:
        return Score(
            value=92,
            hot=True,
            reason="Сайт недоступен или не отвечает — нужен новый сайт/хостинг",
        )

    points = BASE_OK
    reasons: list[str] = []

    if not audit.has_ssl:
        points += W_NO_SSL
        reasons.append("нет SSL (HTTP-сайт)")

    if audit.load_time_ms is not None and audit.load_time_ms > 3000:
        points += W_SLOW
        reasons.append("медленная загрузка")

    if not audit.is_responsive:
        points += W_NOT_RESPONSIVE
        reasons.append("не адаптивен под мобильные")

    outdated = [s for s in (audit.tech_signals or []) if s in OUTDATED_SIGNALS]
    points += min(W_OUTDATED_MAX, W_OUTDATED_PER_SIGNAL * len(outdated))
    if outdated:
        reasons.append("устаревшие технологии/дизайн")

    if not audit.is_modern and not outdated:
        points += W_NOT_MODERN
        reasons.append("дизайн выглядит устаревшим")

    points = max(0, min(100, int(points)))
    hot = points >= 70
    reason = "; ".join(reasons) if reasons else "Сайт современный — потребность минимальна"

    return Score(value=points, hot=hot, reason=reason)
