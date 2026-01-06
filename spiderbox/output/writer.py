import logging
from abc import ABC, abstractmethod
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
