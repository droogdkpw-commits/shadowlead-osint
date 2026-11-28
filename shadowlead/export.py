"""XLSX export via openpyxl with a styled header (dark fill, neon-green font).

Export is deliberately *bullet-proof*: writing to the requested path can fail
for many environmental reasons (the file is open in Excel, the folder is locked
by antivirus, the process runs inside a sandbox that only allows the project
directory, etc.).  Instead of crashing the whole run, :func:`export_xlsx`
walks through a list of progressively safer locations and reports the path
that actually worked.  Only if *every* location is unwritable does it raise
:class:`ExportError` with an actionable message.
"""

from __future__ import annotations

import os
import sys
import tempfile
import time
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


class ExportError(RuntimeError):
    """Raised only when the workbook cannot be written anywhere at all."""

    def __init__(self, attempts: list[tuple[str, str]]) -> None:
        self.attempts = attempts
        tail = " | ".join(f"{path} ({err})" for path, err in attempts[-4:])
        super().__init__(
            "Не удалось сохранить .xlsx ни в один доступный путь. "
            f"Последние попытки: {tail or 'нет'}. "
            'Укажите доступную папку: --out "./leads.xlsx" либо SHADOWLEAD_OUT_DIR=<папка>'
        )


def _yes(value: bool) -> str:
    return "Да" if value else "Нет"


def _build_workbook(results: list[Result]) -> Workbook:
    """Create the styled workbook in memory."""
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
    return wb


def _unique(path: Path) -> Path:
    """Return a sibling path with a timestamp+PID suffix (bypasses file locks)."""
    suffix = path.suffix or ".xlsx"
    stem = path.stem or "leads"
    return path.with_name(f"{stem}_{time.strftime('%Y%m%d_%H%M%S')}_{os.getpid()}{suffix}")


def _safe_tempdir() -> Path | None:
    """``tempfile.gettempdir()`` may raise in restricted/sandboxed environments."""
    try:
        return Path(tempfile.gettempdir())
    except Exception:  # noqa: BLE001 - fall back to other candidates
        return None


def intended_path(path: str | Path) -> Path:
    """Normalize the requested destination (a directory means ``<dir>/leads.xlsx``)."""
    target = Path(path).expanduser()
    if target.exists() and target.is_dir():
        target = target / "leads.xlsx"
    return target


def _candidate_paths(path: str | Path) -> list[Path]:
    """Requested path first, then progressively safer fallbacks (deduped)."""
    target = intended_path(path)
    name = target.name or "leads.xlsx"

    try:
        cwd = Path.cwd()
    except Exception:  # noqa: BLE001
        cwd = None
    home = Path.home()

    raw: list[Path] = [
        target,                              # 1. как попросил пользователь
        _unique(target),                     # 2. тот же каталог, уникальное имя (файл занят)
    ]
    if cwd is not None:
        raw += [cwd / name, _unique(cwd / name)]  # 3. рабочий каталог проекта

    # 4. явный override (полезно в песочницах/CI): SHADOWLEAD_OUT_DIR
    env_dir = os.environ.get("SHADOWLEAD_OUT_DIR", "").strip()
    if env_dir:
        try:
            raw += [Path(env_dir) / name, _unique(Path(env_dir) / name)]
        except Exception:  # noqa: BLE001
            pass

    # 5. системный temp (в песочнице может быть = рабочая папка или быть недоступным)
    tmp = _safe_tempdir()
    if tmp is not None:
        raw += [tmp / name, tmp / "DROOG_TOOLS" / name, _unique(tmp / "DROOG_TOOLS" / name)]

    # 6. рядом с Python-окружением (venv). В песочницах/ограниченных средах это
    #    часто единственная папка с записью; путь печатается пользователю.
    try:
        env_out = Path(sys.prefix).parent / "DROOG_OUT"
        raw += [env_out / name, _unique(env_out / name)]
    except Exception:  # noqa: BLE001
        pass

    # 7. домашний каталог
    raw += [home / "DROOG_TOOLS" / name, _unique(home / "DROOG_TOOLS" / name)]

    seen: set[str] = set()
    unique: list[Path] = []
    for cand in raw:
        key = str(cand).lower()
        if key not in seen:
            seen.add(key)
            unique.append(cand)
    return unique


def _cleanup_openpyxl_temps() -> None:
    """Remove openpyxl's intermediate worksheet temp files right away.

    openpyxl streams each worksheet through ``NamedTemporaryFile`` and cleans
    them up only at process exit; we redirect them next to the output file, so
    we also tidy them immediately to avoid leaving junk behind.
    """
    try:
        from openpyxl.worksheet import _writer as _openpyxl_writer

        for tmp in list(_openpyxl_writer.ALL_TEMP_FILES):
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
        _openpyxl_writer.ALL_TEMP_FILES.clear()
    except Exception:  # noqa: BLE001 - cleanup is best-effort
        pass


def _save(wb: Workbook, path: Path) -> str:
    """Write ``wb`` to ``path`` (creating parents) and return the absolute path.

    ``openpyxl`` internally writes each sheet to ``NamedTemporaryFile`` in the
    system temp directory.  In restricted environments (Windows sandbox, locked
    TEMP, no writable %TEMP%) that alone makes *every* save fail with
    ``FileNotFoundError: No usable temporary directory`` — even when the target
    folder itself is perfectly writable.  So we temporary point ``tempfile`` at
    the output folder for the duration of the save.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    previous_tempdir = tempfile.tempdir
    tempfile.tempdir = str(path.parent)
    try:
        wb.save(path)
    finally:
        tempfile.tempdir = previous_tempdir
        _cleanup_openpyxl_temps()
    return str(path.resolve())


def export_xlsx(results: list[Result], path: str | Path) -> str:
    """Write ``results`` to an ``.xlsx`` file and return the resolved path.

    Never fails because of a single bad destination: tries the requested path,
    then a lock-safe sibling filename, then the working directory and temp/home
    fallbacks. Raises :class:`ExportError` only when every candidate fails.
    """
    wb = _build_workbook(results)
    attempts: list[tuple[str, str]] = []

    for cand in _candidate_paths(path):
        try:
            return _save(wb, cand)
        except Exception as exc:  # noqa: BLE001 - any save failure -> next candidate
            attempts.append((str(cand), f"{type(exc).__name__}: {exc}"))

        # Read-only target? Clear the attribute and retry the same path once.
        try:
            if cand.exists():
                os.chmod(cand, 0o666)
                return _save(wb, cand)
        except Exception as exc:  # noqa: BLE001
            attempts.append((str(cand), f"retry: {type(exc).__name__}: {exc}"))

    raise ExportError(attempts)
