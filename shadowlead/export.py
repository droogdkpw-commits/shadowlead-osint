"""XLSX export via openpyxl with a styled header (dark fill, neon-green font)."""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from shadowlead.models import Result

HEADERS = [
    "Компания",
    "Город",
    "Ниша",
    "Сайт",
    "Статус",
    "SSL",
    "Время загрузки мс",
    "Адаптивность",
    "Устаревший дизайн",
    "Оценка уязвимости",
    "Горячий лид",
    "Причина",
]

HEADER_BG = "030305"  # dark #030305
HEADER_FG = "00ff9d"  # neon green #00ff9d

_COLUMN_WIDTHS = [28, 18, 16, 40, 10, 8, 18, 14, 18, 18, 12, 46]


def _yes(value: bool) -> str:
    return "Да" if value else "Нет"


def export_xlsx(results: list[Result], path: str | Path) -> str:
    """Write ``results`` to an ``.xlsx`` file and return the resolved path."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Лиды"

    ws.append(HEADERS)

    header_fill = PatternFill("solid", fgColor=HEADER_BG)
    header_font = Font(color=HEADER_FG, bold=True)
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for r in results:
        aud = r.audit
        ws.append(
            [
                r.lead.name,
                r.lead.city,
                r.lead.niche,
                r.lead.site or "",
                "OK" if aud.reachable else "FAIL",
                _yes(aud.has_ssl),
                aud.load_time_ms if aud.load_time_ms is not None else "",
                _yes(aud.is_responsive),
                _yes(not aud.is_modern),
                r.score.value,
                _yes(r.score.hot),
                r.score.reason,
            ]
        )

    for idx, width in enumerate(_COLUMN_WIDTHS, start=1):
        ws.column_dimensions[get_column_letter(idx)].width = width

    ws.freeze_panes = "A2"

    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return str(out.resolve())
