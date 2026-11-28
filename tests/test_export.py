"""Tests for the XLSX exporter (writes to a temp directory)."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
from unittest import mock

import openpyxl
from openpyxl import load_workbook

from shadowlead.export import HEADERS, ExportError, export_xlsx, intended_path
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


def test_export_falls_back_when_target_dir_is_unusable() -> None:
    """If the requested parent can't be used, a fallback location must win."""
    with tempfile.TemporaryDirectory() as tmp:
        blocker = Path(tmp) / "blocker"
        blocker.write_text("not a directory", encoding="utf-8")
        target = blocker / "out.xlsx"  # parent is a file -> mkdir() fails

        old_cwd = os.getcwd()
        try:
            os.chdir(tmp)  # so the "cwd" fallback stays inside the temp dir
            exported = export_xlsx([_make_result()], str(target))
            exported_path = Path(exported)
            assert exported_path.exists()
            assert exported_path != target
            exported_path.unlink(missing_ok=True)
        finally:
            os.chdir(old_cwd)


def test_export_uses_unique_name_when_target_file_is_locked() -> None:
    """A locked ``leads.xlsx`` must not kill the run: a sibling file is used."""
    real_save = openpyxl.workbook.workbook.Workbook.save

    def fake_save(self, filename):  # noqa: ANN001 - test double
        if Path(filename).name == "leads.xlsx":
            raise PermissionError(13, "file is locked", str(filename))
        return real_save(self, filename)

    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "leads.xlsx"
        target.write_text("pretend this is open in Excel", encoding="utf-8")
        with mock.patch.object(openpyxl.workbook.workbook.Workbook, "save", fake_save):
            exported = export_xlsx([_make_result()], str(target))

        exported_path = Path(exported)
        assert exported_path.exists()
        assert exported_path.name != "leads.xlsx"
        assert exported_path.parent == target.parent
        exported_path.unlink(missing_ok=True)


def test_export_raises_clear_error_when_nowhere_writable() -> None:
    """Only when every location fails do we raise a friendly ExportError."""
    from shadowlead import export as export_module

    with mock.patch.object(
        export_module, "_save", side_effect=PermissionError(13, "denied", "x")
    ):
        try:
            export_xlsx([_make_result()], "leads.xlsx")
        except ExportError as exc:
            assert exc.attempts
            assert "Не удалось сохранить" in str(exc)
        else:  # pragma: no cover - failure path
            raise AssertionError("ExportError was not raised")


def test_intended_path_directory_means_leads_xlsx() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        assert intended_path(tmp) == Path(tmp) / "leads.xlsx"
        explicit = Path(tmp) / "custom.xlsx"
        assert intended_path(str(explicit)) == explicit
