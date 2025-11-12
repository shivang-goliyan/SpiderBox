import click
from rich.console import Console

console = Console()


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
    console.print("[dim]crawl not implemented yet[/dim]")
