import json as json_mod

import click
from rich.console import Console
from rich.table import Table

from spiderbox.core.exceptions import DetectionError
from spiderbox.db.store import SpiderboxDB
from spiderbox.detect.engine import DetectionEngine

console = Console()

_CONFIDENCE_COLORS = {
    "high": "red bold",
    "medium": "yellow",
    "low": "green",
}


def _confidence_label(score: float) -> tuple[str, str]:
    if score >= 0.7:
        return "HIGH", _CONFIDENCE_COLORS["high"]
    if score >= 0.4:
        return "MEDIUM", _CONFIDENCE_COLORS["medium"]
    return "LOW", _CONFIDENCE_COLORS["low"]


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

    label, color = _confidence_label(result.confidence)

    table = Table(title="Detection Result", show_header=False, border_style="dim")
    table.add_column("field", style="bold")
    table.add_column("value")

    table.add_row("System", result.system)
    table.add_row("Confidence", f"[{color}]{result.confidence:.1%} ({label})[/{color}]")
    if result.version:
        table.add_row("Version", result.version)

    if result.raw_signals:
        for signal_type, names in result.raw_signals.items():
            if names:
                table.add_row(f"Signals ({signal_type})", ", ".join(names))

    console.print(table)
