"""Tests for the XLSX exporter (writes to a temp directory)."""

from __future__ import annotations

import tempfile
from pathlib import Path

from openpyxl import load_workbook

from shadowlead.export import HEADERS, export_xlsx
from shadowlead.models import Lead, Result, Score, SiteAudit


def _rgb_hex(color) -> str:
    """Normalize an openpyxl color to a 6-char uppercase RGB hex string."""
    value = (color.rgb if color is not None else "") or ""
    value = str(value).lstrip("#").upper()
    if len(value) == 8:  # strip an alpha channel, if present
        value = value[2:]
    return value


def _make_result() -> Result:
    lead = Lead(
        name="Тест ООО",
        city="Москва",
        niche="Строительство",
        site="http://test.example.com",
    )
    audit = SiteAudit(
        url=lead.site,
        status_code=200,
        load_time_ms=1234.5,
        has_ssl=False,
        is_responsive=False,
        is_modern=False,
        tech_signals=["table-layout"],
        reachable=True,
    )
    sc = Score(value=82, hot=True, reason="нет SSL; устаревшие технологии/дизайн")
    return Result(lead=lead, audit=audit, score=sc)


def test_export_writes_xlsx_with_styled_header() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "nested" / "out.xlsx"
        exported = export_xlsx([_make_result()], str(out))

        assert Path(exported).exists()
        wb = load_workbook(exported)
        ws = wb.active

        # Header row matches the required columns.
        for col, expected in enumerate(HEADERS, start=1):
            assert ws.cell(1, col).value == expected

        # Header styling: dark fill + neon-green bold font.
        header_cell = ws.cell(1, 1)
        assert header_cell.font.bold is True
        assert _rgb_hex(header_cell.font.color) == "00FF9D"
        assert _rgb_hex(header_cell.fill.fgColor) == "030305"

        # Data row.
        assert ws.cell(2, 1).value == "Тест ООО"
        assert ws.cell(2, 10).value == 82
        assert ws.cell(2, 11).value == "Да"
        assert ws.cell(2, 12).value == "нет SSL; устаревшие технологии/дизайн"


def test_export_empty_results_still_writes_header() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "empty.xlsx"
        exported = export_xlsx([], str(out))
        wb = load_workbook(exported)
        assert wb.active.cell(1, 1).value == "Компания"
        assert wb.active.max_row == 1
