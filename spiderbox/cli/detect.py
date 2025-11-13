import click
from rich.console import Console

console = Console()


@click.command()
@click.argument("url")
@click.option("--skip-cache", is_flag=True, help="Ignore cached detection results.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
@click.pass_context
def detect(ctx: click.Context, url: str, skip_cache: bool, as_json: bool) -> None:
    """Probe URL and identify its bot detection system."""
    console.print("[dim]detect not implemented yet[/dim]")
