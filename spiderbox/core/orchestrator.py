from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from lxml import html as lxml_html

from spiderbox.core.exceptions import SpiderboxError
from spiderbox.core.models import DetectionResult, EvasionProfile, ScrapeMetadata
from spiderbox.db.store import SpiderboxDB
from spiderbox.detect.engine import DetectionEngine
from spiderbox.extract.extractor import Extractor
from spiderbox.output.writer import get_writer
from spiderbox.proxy.pool import ProxyPool
from spiderbox.stealth.browser import StealthManager
from spiderbox.stealth.tls import StealthSession

log = logging.getLogger(__name__)

_STEALTH_RANKS = {"low": 0, "medium": 1, "high": 2}

_DEFAULT_EVASION = EvasionProfile(
    stealth_level="low",
    require_browser=False,
    tls_rotation=False,
    min_delay_ms=500,
    proxy_type="datacenter",
)


class CrawlOrchestrator:
    def __init__(
        self,
        db: SpiderboxDB,
        proxy_pool: ProxyPool,
        config: dict[str, Any],
    ) -> None:
        self._db = db
        self._pool = proxy_pool
        self._config = config
        self._detector = DetectionEngine(db)
        self._stealth = StealthManager()
        self._extractor = Extractor()

    async def crawl(
        self,
        url: str,
        depth: int = 1,
        output_format: str = "json",
        stealth_level: str = "medium",
        output_dir: Path = Path("./output"),
        no_browser: bool = False,
        no_rate_limit: bool = False,
        skip_detection: bool = False,
        proxy_url: str | None = None,
        user_agent: str | None = None,
        on_progress: Callable[[str, int], None] | None = None,
    ) -> ScrapeMetadata:
        raise NotImplementedError


def _extract_links(html: str, base_url: str) -> list[str]:
    base_parsed = urlparse(base_url)
    base_domain = base_parsed.netloc
    base_clean = f"{base_parsed.scheme}://{base_domain}{base_parsed.path}"

    try:
        tree = lxml_html.fromstring(html)
        tree.make_links_absolute(base_url)
    except Exception:
        return []

    seen: dict[str, None] = {}
    for el in tree.cssselect("a[href]"):
        href = el.get("href", "")
        if not href or href.startswith(("#", "javascript:", "mailto:")):
            continue

        parsed = urlparse(href)
        if parsed.netloc != base_domain:
            continue
        if parsed.scheme not in ("http", "https"):
            continue

        clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        if parsed.query:
            clean += f"?{parsed.query}"
        if clean == base_clean:
            continue
        seen[clean] = None

    return list(seen)
