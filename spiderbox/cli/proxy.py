from pathlib import Path

import click
from rich.console import Console
from rich.table import Table

from spiderbox.core.exceptions import ProxyError
from spiderbox.db.store import SpiderboxDB
from spiderbox.proxy.pool import ProxyPool

console = Console()


def _get_pool(ctx: click.Context) -> ProxyPool:
    db_path = ctx.obj.get("db") if ctx.obj else None
    db = SpiderboxDB(db_path=Path(db_path) if db_path else None)
    db.connect()
    db.init_tables()
    return ProxyPool(db)


@click.group()
@click.pass_context
def proxy(ctx: click.Context) -> None:
    """Manage the proxy pool."""


@proxy.command("add")
@click.argument("proxy_url")
@click.pass_context
def proxy_add(ctx: click.Context, proxy_url: str) -> None:
    """Add a proxy to the pool."""
    pool = _get_pool(ctx)
    try:
        entry = pool.add(proxy_url)
        console.print(
            f"[green]added[/green] proxy {entry.id}: {entry.host}:{entry.port} ({entry.protocol})"
        )
    except ProxyError as e:
        console.print(f"[red]error:[/red] {e}")
        raise SystemExit(1) from e


@proxy.command("list")
@click.pass_context
def proxy_list(ctx: click.Context) -> None:
    """Show all proxies in the pool."""
    pool = _get_pool(ctx)
    entries = pool.list_all()

    if not entries:
        console.print("[dim]no proxies in pool[/dim]")
        return

    table = Table(title="Proxy Pool")
    table.add_column("ID", style="cyan", justify="right")
    table.add_column("Host")
    table.add_column("Port", justify="right")
    table.add_column("Protocol")
    table.add_column("Active")

    for e in entries:
        status = "[green]yes[/green]" if e.active else "[red]no[/red]"
        table.add_row(str(e.id), e.host, str(e.port), e.protocol, status)

    console.print(table)


@proxy.command("remove")
@click.argument("id", type=int)
@click.pass_context
def proxy_remove(ctx: click.Context, id: int) -> None:
    """Deactivate a proxy by ID."""
    pool = _get_pool(ctx)
    try:
        pool.remove(id)
        console.print(f"[yellow]deactivated[/yellow] proxy {id}")
    except ProxyError as e:
        console.print(f"[red]error:[/red] {e}")
        raise SystemExit(1) from e


@proxy.command("health")
@click.option("--domain", default=None, help="Filter by domain.")
@click.pass_context
def proxy_health(ctx: click.Context, domain: str | None) -> None:
    """Show health scores for proxies."""
    pool = _get_pool(ctx)
    report = pool.health_report(domain=domain)

    if not report:
        console.print("[dim]no health data yet[/dim]")
        return

    table = Table(title=f"Proxy Health{f' — {domain}' if domain else ''}")
    table.add_column("Proxy", style="cyan")
    table.add_column("Protocol")
    table.add_column("Domain")
    table.add_column("Score", justify="right")
    table.add_column("OK", justify="right", style="green")
    table.add_column("Fail", justify="right", style="red")
    table.add_column("Avg Latency", justify="right")
    table.add_column("Status")

    for r in report:
        score = float(str(r["score"]))
        if score >= 0.7:
            score_str = f"[green]{score:.3f}[/green]"
        elif score >= 0.4:
            score_str = f"[yellow]{score:.3f}[/yellow]"
        else:
            score_str = f"[red]{score:.3f}[/red]"

        status = "[red]quarantined[/red]" if r["quarantined"] else "[green]active[/green]"
        latency = f"{r['avg_latency_ms']}ms" if r["avg_latency_ms"] else "-"

        table.add_row(
            str(r["host"]),
            str(r["protocol"]),
            str(r["domain"]),
            score_str,
            str(r["successes"]),
            str(r["failures"]),
            latency,
            status,
        )

    console.print(table)
