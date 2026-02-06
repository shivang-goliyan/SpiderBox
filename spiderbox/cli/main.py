import logging
import sys

import click
from rich.console import Console

from spiderbox import __version__
from spiderbox.core.config import load_config
from spiderbox.core.exceptions import ConfigError

console = Console()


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

    try:
        config = load_config({"verbose": verbose or None, "quiet": quiet or None, "db_path": db})
    except ConfigError as exc:
        console.print(f"[red]config error:[/] {exc}")
        sys.exit(2)

    if config.verbose:
        logging.basicConfig(level=logging.DEBUG, format="%(name)s %(message)s")

    ctx.obj["config"] = config
    ctx.obj["verbose"] = config.verbose
    ctx.obj["quiet"] = config.quiet
    ctx.obj["db"] = config.db_path


from spiderbox.cli.crawl import crawl  # noqa: E402
from spiderbox.cli.detect import detect  # noqa: E402
from spiderbox.cli.proxy import proxy  # noqa: E402

cli.add_command(crawl)
cli.add_command(detect)
cli.add_command(proxy)
