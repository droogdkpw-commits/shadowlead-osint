"""Rich CLI for ShadowLead-OSINT — DROOG.DIGITAL OS."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path
from typing import Sequence

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from shadowlead import __version__
from shadowlead.collectors.demo import DemoCollector
from shadowlead.collectors.yandex_maps import YandexMapsCollector
from shadowlead.config import BRAND, EMAIL, PORTFOLIO_URL, TELEGRAM, TELEGRAM_URL, load_settings
from shadowlead.export import intended_path
from shadowlead.engine import Engine
from shadowlead.models import Result

_BANNER = """\
+==============================================================+
|  SHADOWLEAD-OSINT   //   DROOG.DIGITAL OS v1.0               |
|  ASYNC CLIENT-HUNTING & SITE-AUDIT COMBINE                   |
+==============================================================+
"""


def _configure_stdio() -> None:
    """Force UTF-8 on stdio so Unicode (incl. Cyrillic) never breaks pipes.

    On Windows a redirected/legacy console may default to cp1251/cp866, which
    cannot encode box-drawing or emoji glyphs and would raise UnicodeEncodeError.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except Exception:  # noqa: BLE001
                pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="shadowlead",
        description="Async client-hunting & site-audit combine (DROOG.DIGITAL OS).",
    )
    parser.add_argument("niche", nargs="?", default="", help="Ниша бизнеса, напр. «строительство»")
    parser.add_argument("city", nargs="?", default="", help="Город, напр. «Москва»")
    parser.add_argument("--limit", type=int, default=20, help="Максимум лидов (по умолчанию 20)")
    parser.add_argument(
        "-o",
        "-out",
        "--out",
        dest="out",
        default="leads.xlsx",
        help="Путь к .xlsx (по умолчанию leads.xlsx). Если папка недоступна "
        "или файл занят — сохраняется в резервное место, точный путь печатается.",
    )
    parser.add_argument("--demo", action="store_true", help="Офлайн-демо-источник (по умолчанию)")
    parser.add_argument(
        "--collector",
        choices=["demo", "yandex_maps"],
        default="demo",
        help="Источник лидов: demo (офлайн) или yandex_maps (OPT-IN, см. ToS)",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Число параллельных запросов (по умолчанию 10)",
    )
    parser.add_argument("--version", action="version", version=f"shadowlead {__version__}")
    return parser


def _print_banner(console: Console) -> None:
    console.print(Text(_BANNER, style="bold #00ff9d"))
    console.print(Text(f"SHADOWLEAD-OSINT // {BRAND} OS v1.0", style="bold #00ff9d"))
    console.print(Text("ASYNC CLIENT-HUNTING & SITE-AUDIT COMBINE", style="#00e5ff"))
    console.print(Text(f"Portfolio: {PORTFOLIO_URL}", style="dim"))
    console.print(Text(f"Telegram: {TELEGRAM} ({TELEGRAM_URL})  |  Email: {EMAIL}", style="dim"))
    console.print(Text("=" * 78, style="#ff2ec4"))


def _make_collector(args: argparse.Namespace, settings):
    if args.collector == "yandex_maps":
        return YandexMapsCollector(settings)
    return DemoCollector()


def _score_style(value: int) -> str:
    if value >= 70:
        return "bold #00ff9d"
    if value >= 40:
        return "bold #ffb300"
    return "bold #ff3355"


def _same_path(a: Path, b: Path) -> bool:
    try:
        return a.resolve() == b.resolve()
    except OSError:
        return str(a) == str(b)


def _render_results(console: Console, results: list[Result], out: str | None) -> None:
    if not results:
        console.print("[#ffb300]Результатов нет.[/]")
        return

    table = Table(
        title="Топ лидов по уязвимости",
        header_style="bold #00ff9d",
        border_style="#00e5ff",
        title_style="bold #ff2ec4",
    )
    table.add_column("#", justify="right", style="dim")
    table.add_column("Компания")
    table.add_column("Город")
    table.add_column("Ниша")
    table.add_column("Сайт", overflow="ellipsis")
    table.add_column("Оценка", justify="right")
    table.add_column("Горячий", justify="center")
    table.add_column("Причина", overflow="fold")

    hot = 0
    total = 0
    for i, r in enumerate(results, 1):
        s = r.score
        total += s.value
        hot += 1 if s.hot else 0
        table.add_row(
            str(i),
            r.lead.name,
            r.lead.city,
            r.lead.niche,
            r.lead.site or "—",
            Text(str(s.value), style=_score_style(s.value)),
            "ДА" if s.hot else "—",
            s.reason,
        )

    console.print(table)

    avg = total / len(results)
    summary = Panel(
        f"Лидов: [bold #00ff9d]{len(results)}[/]  |  "
        f"Горячих: [bold #00ff9d]{hot}[/]  |  "
        f"Средняя уязвимость: [bold #ffb300]{avg:.1f}[/]/100\n"
        + (f"Файл: [bold #00ff9d]{out}[/]" if out else "Экспорт: не сохранён"),
        title="Сводка",
        border_style="#ff2ec4",
    )
    console.print(summary)


def main(argv: Sequence[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    console = Console()
    _print_banner(console)
    settings = load_settings(workers=args.workers)

    exported: str | None = None
    try:
        collector = _make_collector(args, settings)
        engine = Engine(collector, settings, console)
        results, exported = asyncio.run(
            engine.run(args.niche, args.city, args.limit, args.out)
        )
    except KeyboardInterrupt:
        console.print("[#ff3355]Прервано пользователем.[/]")
        return 130
    except Exception as exc:  # noqa: BLE001
        console.print(f"[#ff3355]Ошибка: {exc}[/]")
        return 1

    _render_results(console, results, exported)
    if results:
        if exported:
            if _same_path(intended_path(args.out), Path(exported)):
                console.print(f"[#00ff9d][OK] Готово:[/] {exported}")
            else:
                console.print(
                    f"[#ffb300][!] Исходный путь был недоступен — "
                    f"файл сохранён в:[/] [#00ff9d]{exported}[/]"
                )
        else:
            console.print(
                "[#ffb300][!] Файл не сохранён — результаты показаны выше.[/]"
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
