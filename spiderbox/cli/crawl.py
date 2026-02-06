import asyncio
import logging
import sys
import time
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from spiderbox.core.config import SpiderboxConfig
from spiderbox.core.exceptions import SpiderboxError
from spiderbox.core.models import ScrapeMetadata
from spiderbox.core.orchestrator import CrawlOrchestrator
from spiderbox.db.store import SpiderboxDB
from spiderbox.proxy.pool import ProxyPool

console = Console()
log = logging.getLogger(__name__)


@click.command()
@click.argument("url")
@click.option("-d", "--depth", type=int, default=None, help="Link-follow depth (0 = single page).")
@click.option(
    "-o",
    "--output",
    "output_fmt",
    type=click.Choice(["json", "csv", "sqlite"]),
    default=None,
    help="Output format.",
)
@click.option("--output-dir", type=click.Path(), default=None, help="Output directory.")
@click.option(
    "-s",
    "--stealth",
    type=click.Choice(["low", "medium", "high"]),
    default=None,
    help="Stealth level.",
)
@click.option("--no-browser", is_flag=True, help="HTTP only, skip Playwright.")
@click.option("--no-rate-limit", is_flag=True, help="Disable rate limiting.")
@click.option("--skip-detection", is_flag=True, help="Skip anti-detection probe.")
@click.option("--proxy", "proxy_url", default=None, help="Specific proxy URL to use.")
@click.option("--user-agent", default=None, help="Override User-Agent string.")
@click.pass_context
def crawl(
    ctx: click.Context,
    url: str,
    depth: int | None,
    output_fmt: str | None,
    output_dir: str | None,
    stealth: str | None,
    no_browser: bool,
    no_rate_limit: bool,
    skip_detection: bool,
    proxy_url: str | None,
    user_agent: str | None,
) -> None:
    """Run a full scrape on URL with auto-detection and stealth."""
    config: SpiderboxConfig = ctx.obj.get("config", SpiderboxConfig())

    depth = depth if depth is not None else config.depth
    output_fmt = output_fmt or config.output
    output_dir = output_dir or config.output_dir
    stealth = stealth or config.stealth

    db_path = config.db_path
    crawl_start = time.monotonic()

    def on_progress(status: str, pages: int) -> None:
        elapsed = time.monotonic() - crawl_start
        console.print(
            f"  [dim]{status}[/] — {pages} pages — {elapsed:.1f}s",
            end="\r",
            highlight=False,
        )

    try:
        with SpiderboxDB(db_path=Path(db_path) if db_path else None) as db:
            pool = ProxyPool(db)
            orchestrator = CrawlOrchestrator(db, pool, {})

            console.print(f"\n[bold]spiderbox[/] crawling [cyan]{url}[/]")
            console.print(
                f"  depth={depth}  stealth={stealth}  output={output_fmt}  "
                f"browser={'off' if no_browser else 'on'}"
            )
            console.print()

            metadata = asyncio.run(
                orchestrator.crawl(
                    url=url,
                    depth=depth,
                    output_format=output_fmt,
                    stealth_level=stealth,
                    output_dir=Path(output_dir),
                    no_browser=no_browser,
                    no_rate_limit=no_rate_limit,
                    skip_detection=skip_detection,
                    proxy_url=proxy_url,
                    user_agent=user_agent,
                    on_progress=on_progress,
                )
            )

            console.print()
            _print_summary(metadata, output_dir, output_fmt)

            if metadata.failed_urls > 0:
                sys.exit(1)
            sys.exit(0)

    except KeyboardInterrupt:
        console.print("\n\n[yellow]interrupted[/] — partial results may have been saved")
        sys.exit(130)
    except SpiderboxError as exc:
        console.print(f"\n[red]error:[/] {exc}")
        sys.exit(2)
    except Exception as exc:
        log.debug("unexpected error", exc_info=True)
        console.print(f"\n[red]fatal:[/] {exc}")
        sys.exit(2)


def _print_summary(metadata: ScrapeMetadata, output_dir: str, fmt: str) -> None:
    table = Table(show_header=False, show_edge=False, pad_edge=False, box=None)
    table.add_column("k", style="dim", width=14)
    table.add_column("v")

    table.add_row("pages", str(metadata.page_count))
    table.add_row("duration", f"{metadata.duration_ms}ms")
    table.add_row("detection", metadata.detection_system or "none")
    table.add_row("stealth", metadata.stealth_level)
    table.add_row("status", str(metadata.status_code or "—"))

    if metadata.failed_urls:
        table.add_row("failed", f"[yellow]{metadata.failed_urls}[/]")

    if fmt != "sqlite":
        table.add_row("output", output_dir)

    if metadata.proxy_id:
        table.add_row("proxy", f"id={metadata.proxy_id}")

    title = "[bold green]crawl complete[/]"
    if metadata.failed_urls:
        title = "[bold yellow]crawl complete (partial)[/]"

    console.print(Panel(table, title=title, expand=False))
