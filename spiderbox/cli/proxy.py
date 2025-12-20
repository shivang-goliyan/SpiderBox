import click
from pathlib import Path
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
        console.print(f"[green]added[/green] proxy {entry.id}: {entry.host}:{entry.port} ({entry.protocol})")
    except ProxyError as e:
        console.print(f"[red]error:[/red] {e}")
        raise SystemExit(1)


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
        raise SystemExit(1)

