"""Async orchestration: collect -> audit -> score -> export.

The pipeline uses:
  * a ``asyncio.Semaphore`` for bounded concurrency,
  * ``tenacity`` retries (collection step here; the network fetch retries live
    inside :func:`shadowlead.auditors.site_audit.audit`),
  * a rich ``Progress`` bar for live feedback.
"""

from __future__ import annotations

import asyncio

import aiohttp
from rich.console import Console
from rich.progress import (
    BarColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
)
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from shadowlead.auditors.scoring import score
from shadowlead.auditors.site_audit import audit
from shadowlead.collectors.base import Collector
from shadowlead.config import Settings
from shadowlead.export import ExportError, export_xlsx
from shadowlead.models import Lead, Result


class Engine:
    """Drives the async pipeline with bounded concurrency and retries."""

    def __init__(self, collector: Collector, settings: Settings, console: Console) -> None:
        self.collector = collector
        self.settings = settings
        self.console = console

    async def _collect(self, niche: str, city: str, limit: int) -> list[Lead]:
        # Tenacity retries the whole collection step for transient failures.
        retryer = AsyncRetrying(
            stop=stop_after_attempt(max(1, self.settings.retries)),
            wait=wait_exponential(multiplier=1.0, min=0.0, max=3.0),
            retry=retry_if_exception_type(Exception),
            reraise=True,
        )
        return await retryer(self.collector.collect, niche, city, limit)

    async def run(
        self, niche: str, city: str, limit: int, out: str | None
    ) -> tuple[list[Result], str | None]:
        """Run the full pipeline.

        Returns ``(results, exported_path)``. ``exported_path`` is ``None`` when
        no export was requested. A failed export never aborts the run: the
        results are still printed and a friendly warning is shown.
        """
        self.console.print("[bold #00e5ff][+] Сбор лидов...[/]")
        leads = await self._collect(niche, city, limit)
        self.console.print(f"[#00ff9d]Найдено лидов:[/] {len(leads)}")

        if not leads:
            self.console.print("[#ffb300]Не найдено ни одного лида — экспорт пропущен.[/]")
            return [], None

        results: list[Result] = []
        semaphore = asyncio.Semaphore(self.settings.workers)
        session = aiohttp.ClientSession(
            headers={"User-Agent": self.settings.user_agent},
            timeout=aiohttp.ClientTimeout(total=self.settings.total_timeout),
        )

        async def worker(lead: Lead) -> None:
            async with semaphore:
                aud = await audit(lead.site, self.settings, session)
            results.append(Result(lead=lead, audit=aud, score=score(lead, aud)))

        try:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                TimeElapsedColumn(),
                console=self.console,
                transient=False,
            ) as progress:
                task = progress.add_task("[#00e5ff]Аудит сайтов...[/]", total=len(leads))

                async def wrapped(lead: Lead) -> None:
                    await worker(lead)
                    progress.advance(task)

                await asyncio.gather(*(wrapped(lead) for lead in leads))
        finally:
            await session.close()

        # Stable ordering: most vulnerable first, then by name.
        results.sort(key=lambda r: (-r.score.value, r.lead.name.lower()))

        exported: str | None = None
        if out:
            try:
                exported = export_xlsx(results, out)
            except ExportError as exc:
                # Не роняем весь прогон из-за недоступной папки/занятого файла.
                self.console.print(f"[#ffb300][!] XLSX не сохранён:[/] {exc}")
                self.console.print(
                    "[#ffb300]    Результаты ниже. Укажите доступную папку: "
                    '--out "./leads.xlsx" или SHADOWLEAD_OUT_DIR=<папка>[/]'
                )
            except Exception as exc:  # noqa: BLE001 - экспорт не должен ломать прогон
                self.console.print(
                    f"[#ffb300][!] XLSX не сохранён ({type(exc).__name__}): {exc}[/]"
                )

        return results, exported
