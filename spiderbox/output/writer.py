import csv
import io
import json
import logging
from abc import ABC, abstractmethod
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from spiderbox.core.models import ScrapeMetadata
from spiderbox.db.store import SpiderboxDB

log = logging.getLogger(__name__)


class OutputWriter(ABC):
    @abstractmethod
    def write(
        self,
        data: list[dict[str, Any]],
        metadata: ScrapeMetadata,
        path: Path,
    ) -> Path | None:
        ...


def _build_filename(domain: str, ext: str) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    clean = domain.replace(".", "_")
    return f"{clean}_{ts}.{ext}"


class JSONWriter(OutputWriter):
    """Dumps results + metadata to a pretty-printed JSON file."""

    def write(
        self,
        data: list[dict[str, Any]],
        metadata: ScrapeMetadata,
        path: Path,
    ) -> Path:
        path.mkdir(parents=True, exist_ok=True)
        out = path / _build_filename(metadata.domain, "json")

        payload = {
            "metadata": asdict(metadata),
            "results": data,
            "extracted_at": datetime.now(timezone.utc).isoformat(),
        }

        out.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
        log.info("wrote %d results to %s", len(data), out)
        return out


class CSVWriter(OutputWriter):
    """Writes results to CSV with metadata comment header."""

    def write(
        self,
        data: list[dict[str, Any]],
        metadata: ScrapeMetadata,
        path: Path,
    ) -> Path:
        path.mkdir(parents=True, exist_ok=True)
        out = path / _build_filename(metadata.domain, "csv")

        buf = io.StringIO()

        # metadata as comment lines
        meta = asdict(metadata)
        for k, v in meta.items():
            buf.write(f"# {k}: {v}\n")

        if not data:
            out.write_text(buf.getvalue(), encoding="utf-8")
            return out

        headers = list(data[0].keys())
        writer = csv.DictWriter(buf, fieldnames=headers, quoting=csv.QUOTE_ALL)
        writer.writeheader()
        for row in data:
            writer.writerow(row)

        out.write_text(buf.getvalue(), encoding="utf-8")
        log.info("wrote %d rows to %s", len(data), out)
        return out


class SQLiteWriter(OutputWriter):
    """Inserts scrape results directly into the spiderbox database."""

    def __init__(self, db: SpiderboxDB) -> None:
        self._db = db

    def write(
        self,
        data: list[dict[str, Any]],
        metadata: ScrapeMetadata,
        path: Path,
    ) -> None:
        # TODO: batch insert for large result sets
        self._db.execute(
            """INSERT INTO scrape_results
               (url, domain, status_code, detection_system, proxy_id,
                stealth_level, duration_ms, extracted_data)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                metadata.url,
                metadata.domain,
                metadata.status_code,
                metadata.detection_system,
                metadata.proxy_id,
                metadata.stealth_level,
                metadata.duration_ms,
                json.dumps(data, default=str),
            ),
        )
        self._db.commit()
        log.info("saved %d results for %s to db", len(data), metadata.domain)


_WRITERS: dict[str, type[OutputWriter]] = {
    "json": JSONWriter,
    "csv": CSVWriter,
}


def get_writer(fmt: str, *, db: SpiderboxDB | None = None) -> OutputWriter:
    if fmt == "sqlite":
        if db is None:
            raise ValueError("sqlite writer requires a db instance")
        return SQLiteWriter(db)

    cls = _WRITERS.get(fmt)
    if cls is None:
        raise ValueError(f"unknown output format: {fmt}")
    return cls()
