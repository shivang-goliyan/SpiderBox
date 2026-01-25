import asyncio
import logging
import sys
import time
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from spiderbox.core.exceptions import SpiderboxError
from spiderbox.core.orchestrator import CrawlOrchestrator
from spiderbox.db.store import SpiderboxDB
from spiderbox.proxy.pool import ProxyPool

console = Console()
log = logging.getLogger(__name__)


@click.command()
@click.argument("url")
@click.option("-d", "--depth", type=int, default=1, help="Link-follow depth (0 = single page).")
@click.option(
    "-o",
    "--output",
    "output_fmt",
    type=click.Choice(["json", "csv", "sqlite"]),
    default="json",
    help="Output format.",
)
@click.option("--output-dir", type=click.Path(), default="./output", help="Output directory.")
@click.option(
    "-s",
    "--stealth",
    type=click.Choice(["low", "medium", "high"]),
    default="medium",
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
    depth: int,
    output_fmt: str,
    output_dir: str,
    stealth: str,
    no_browser: bool,
    no_rate_limit: bool,
    skip_detection: bool,
    proxy_url: str | None,
    user_agent: str | None,
) -> None:
    """Run a full scrape on URL with auto-detection and stealth."""
    verbose = ctx.obj.get("verbose", False)

    if verbose:
        logging.basicConfig(level=logging.DEBUG, format="%(name)s %(message)s")

    db_path = ctx.obj.get("db")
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

    except KeyboardInterrupt:
        console.print("\n\n[yellow]interrupted[/] — partial results may have been saved")
        sys.exit(130)
    except SpiderboxError as exc:
        console.print(f"\n[red]error:[/] {exc}")
        sys.exit(1)


def _print_summary(metadata: object, output_dir: str, fmt: str) -> None:
    table = Table(show_header=False, show_edge=False, pad_edge=False, box=None)
    table.add_column("k", style="dim", width=14)
    table.add_column("v")

    table.add_row("pages", str(metadata.page_count))  # type: ignore[union-attr]
    table.add_row("duration", f"{metadata.duration_ms}ms")  # type: ignore[union-attr]
    table.add_row("detection", metadata.detection_system or "none")  # type: ignore[union-attr]
    table.add_row("stealth", metadata.stealth_level)  # type: ignore[union-attr]
    table.add_row("status", str(metadata.status_code or "—"))  # type: ignore[union-attr]

    if fmt != "sqlite":
        table.add_row("output", output_dir)

    if metadata.proxy_id:  # type: ignore[union-attr]
        table.add_row("proxy", f"id={metadata.proxy_id}")  # type: ignore[union-attr]

    console.print(Panel(table, title="[bold green]crawl complete[/]", expand=False))
