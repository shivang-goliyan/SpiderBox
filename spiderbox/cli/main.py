import click
from rich.console import Console

from spiderbox import __version__

console = Console()

# TODO: add config file auto-discovery (cwd then ~/.spiderbox/)


@click.group()
@click.version_option(version=__version__, prog_name="spiderbox")
@click.option("-v", "--verbose", is_flag=True, help="Enable debug logging.")
@click.option("-q", "--quiet", is_flag=True, help="Suppress all output except errors.")
@click.option(
    "--db",
    type=click.Path(),
    default=None,
    help="Custom SQLite database path.",
)
@click.pass_context
def cli(ctx: click.Context, verbose: bool, quiet: bool, db: str | None) -> None:
    """spiderbox — intelligent web scraping with anti-detection."""
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["quiet"] = quiet
    ctx.obj["db"] = db


from spiderbox.cli.crawl import crawl  # noqa: E402
from spiderbox.cli.detect import detect  # noqa: E402
from spiderbox.cli.proxy import proxy  # noqa: E402

cli.add_command(crawl)
cli.add_command(detect)
cli.add_command(proxy)
