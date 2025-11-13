import click
from rich.console import Console

console = Console()


@click.group()
def proxy() -> None:
    """Manage the proxy pool."""


@proxy.command("add")
@click.argument("proxy_url")
def proxy_add(proxy_url: str) -> None:
    """Add a proxy to the pool."""
    console.print("[dim]proxy add not implemented yet[/dim]")


@proxy.command("list")
def proxy_list() -> None:
    """Show all proxies in the pool."""
    console.print("[dim]proxy list not implemented yet[/dim]")


@proxy.command("remove")
@click.argument("id", type=int)
def proxy_remove(id: int) -> None:
    """Deactivate a proxy by ID."""
    console.print("[dim]proxy remove not implemented yet[/dim]")


@proxy.command("health")
@click.option("--domain", default=None, help="Filter by domain.")
def proxy_health(domain: str | None) -> None:
    """Show health scores for proxies."""
    console.print("[dim]proxy health not implemented yet[/dim]")
