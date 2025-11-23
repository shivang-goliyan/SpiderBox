import json as json_mod

import click
from rich.console import Console

from spiderbox.core.exceptions import DetectionError
from spiderbox.db.store import SpiderboxDB
from spiderbox.detect.engine import DetectionEngine

console = Console()


@click.command()
@click.argument("url")
@click.option("--skip-cache", is_flag=True, help="Ignore cached detection results.")
@click.option("--json", "as_json", is_flag=True, help="Output as JSON.")
@click.pass_context
def detect(ctx: click.Context, url: str, skip_cache: bool, as_json: bool) -> None:
    """Probe URL and identify its bot detection system."""
    db_path = ctx.obj.get("db") if ctx.obj else None
    db = SpiderboxDB(db_path=db_path) if db_path else SpiderboxDB()
    db.connect()
    db.init_tables()

    engine = DetectionEngine(db)

    try:
        result = engine.probe(url, skip_cache=skip_cache)
    except DetectionError as exc:
        console.print(f"[red]detection failed:[/red] {exc}")
        raise SystemExit(1) from exc
    finally:
        db.close()

    if as_json:
        out = {
            "system": result.system,
            "confidence": result.confidence,
            "version": result.version,
            "signals": result.raw_signals,
        }
        click.echo(json_mod.dumps(out, indent=2))
        return

    console.print(f"System: {result.system}")
    console.print(f"Confidence: {result.confidence:.1%}")
    if result.version:
        console.print(f"Version: {result.version}")
