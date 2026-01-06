import json
import logging
from abc import ABC, abstractmethod
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from spiderbox.core.models import ScrapeMetadata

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
