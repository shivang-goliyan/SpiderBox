from __future__ import annotations

import asyncio
import logging
import time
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
        start = time.monotonic()
        domain = urlparse(url).netloc
        if not domain:
            raise SpiderboxError(f"can't parse domain from {url}")

        progress = on_progress or (lambda *_: None)

        # --- detection ---
        detection = DetectionResult(system="none", confidence=0.0)
        evasion = _DEFAULT_EVASION

        if not skip_detection:
            progress("detecting", 0)
            try:
                detection = self._detector.probe(url)
                evasion = self._detector.get_evasion_profile(detection)
            except Exception as exc:
                log.warning("detection probe failed, continuing: %s", exc)

            recommended = _STEALTH_RANKS.get(evasion.stealth_level, 1)
            chosen = _STEALTH_RANKS.get(stealth_level, 1)
            if chosen < recommended:
                log.warning(
                    "%s detected (confidence %.2f) — recommended stealth '%s' but using '%s'",
                    detection.system,
                    detection.confidence,
                    evasion.stealth_level,
                    stealth_level,
                )

        # --- proxy ---
        proxy_id: int | None = None
        proxy_dict: dict[str, str] | None = None

        if proxy_url:
            proxy_dict = {"server": proxy_url}
        else:
            selected = self._pool.select(domain)
            if selected:
                proxy_dict = {"server": selected.url}
                proxy_id = selected.id
            else:
                log.info("no proxies configured, using direct connection")

        # --- decide scrape method ---
        if no_browser:
            use_browser = False
        elif evasion.require_browser:
            use_browser = True
        elif stealth_level == "low":
            use_browser = False
        else:
            use_browser = True

        delay_ms = 0 if no_rate_limit else evasion.min_delay_ms

        # --- scrape pages ---
        progress("scraping", 0)
        failed_count = 0

        if use_browser:
            try:
                pages, failed_count = await self._crawl_browser(
                    url,
                    depth,
                    stealth_level,
                    detection,
                    proxy_dict,
                    delay_ms,
                    user_agent,
                    progress,
                )
            except ImportError:
                raise SpiderboxError(
                    "playwright is not installed — run: "
                    "pip install playwright && playwright install chromium"
                ) from None
        else:
            pages, failed_count = self._crawl_http(
                url,
                depth,
                proxy_url,
                delay_ms,
                user_agent,
                progress,
            )

        # --- extract ---
        progress("extracting", len(pages))
        all_data: list[dict[str, Any]] = []
        for page_url, html, _ in pages:
            extracted = self._extractor.auto_extract(html)
            extracted["source_url"] = page_url
            all_data.append(extracted)

        # --- output ---
        progress("writing", len(pages))
        duration_ms = int((time.monotonic() - start) * 1000)
        first_status = pages[0][2] if pages else None

        det_system = detection.system if detection.system != "none" else None
        metadata = ScrapeMetadata(
            url=url,
            domain=domain,
            detection_system=det_system,
            proxy_id=proxy_id,
            stealth_level=stealth_level,
            duration_ms=duration_ms,
            status_code=first_status,
            page_count=len(pages),
            failed_urls=failed_count,
        )

        writer = get_writer(
            output_format,
            db=self._db if output_format == "sqlite" else None,
        )
        writer.write(all_data, metadata, output_dir)

        # --- proxy health ---
        if proxy_id and pages:
            self._pool.report_success(proxy_id, domain, duration_ms)

        progress("done", len(pages))
        return metadata

    def _crawl_http(
        self,
        start_url: str,
        depth: int,
        proxy_url: str | None,
        delay_ms: int,
        user_agent: str | None,
        progress: Callable[[str, int], None],
    ) -> tuple[list[tuple[str, str, int | None]], int]:
        session = StealthSession()
        visited: set[str] = set()
        queue: list[tuple[str, int]] = [(start_url, 0)]
        collected: list[tuple[str, str, int | None]] = []
        failed = 0

        extra: dict[str, Any] = {}
        if proxy_url:
            extra["proxies"] = {"http": proxy_url, "https": proxy_url}

        headers: dict[str, str] = {}
        if user_agent:
            headers["User-Agent"] = user_agent

        try:
            while queue:
                url, current_depth = queue.pop(0)
                if url in visited:
                    continue
                visited.add(url)

                try:
                    resp = session.get(url, headers=headers or None, **extra)
                    collected.append((url, resp.text, resp.status_code))
                    progress("scraping", len(collected))
                except Exception as exc:
                    log.warning("failed to fetch %s: %s", url, exc)
                    if not collected:
                        raise SpiderboxError(f"couldn't fetch start url: {exc}") from exc
                    failed += 1
                    continue

                if current_depth < depth:
                    for link in _extract_links(resp.text, url):
                        if link not in visited:
                            queue.append((link, current_depth + 1))

                if delay_ms > 0 and queue:
                    time.sleep(delay_ms / 1000)
        finally:
            session.close()

        return collected, failed

    async def _crawl_browser(
        self,
        start_url: str,
        depth: int,
        stealth_level: str,
        detection: DetectionResult,
        proxy: dict[str, str] | None,
        delay_ms: int,
        user_agent: str | None,
        progress: Callable[[str, int], None],
    ) -> tuple[list[tuple[str, str, int | None]], int]:
        from playwright.async_api import async_playwright

        config = self._stealth.get_browser_config(
            detection,
            stealth_level=stealth_level,
            proxy=proxy,
        )
        if user_agent:
            config["user_agent"] = user_agent

        collected: list[tuple[str, str, int | None]] = []
        visited: set[str] = set()
        queue: list[tuple[str, int]] = [(start_url, 0)]
        failed = 0

        async with async_playwright() as pw:
            browser = await pw.chromium.launch(
                headless=True,
                args=config.get("launch_args", []),
            )
            context = await self._stealth.create_context(browser, config)

            try:
                while queue:
                    url, current_depth = queue.pop(0)
                    if url in visited:
                        continue
                    visited.add(url)

                    html = ""
                    page = await context.new_page()
                    try:
                        resp = await page.goto(
                            url,
                            wait_until="domcontentloaded",
                            timeout=30000,
                        )
                        html = await page.content()
                        status = resp.status if resp else None
                        collected.append((url, html, status))
                        progress("scraping", len(collected))
                    except Exception as exc:
                        log.warning("browser failed on %s: %s", url, exc)
                        if not collected:
                            raise SpiderboxError(f"couldn't load start url: {exc}") from exc
                        failed += 1
                    finally:
                        await page.close()

                    if current_depth < depth and html:
                        for link in _extract_links(html, url):
                            if link not in visited:
                                queue.append((link, current_depth + 1))

                    if delay_ms > 0 and queue:
                        await asyncio.sleep(delay_ms / 1000)
            finally:
                await browser.close()

        return collected, failed


def _extract_links(html: str, base_url: str) -> list[str]:
    base_parsed = urlparse(base_url)
    base_domain = base_parsed.netloc
    base_clean = f"{base_parsed.scheme}://{base_domain}{base_parsed.path}"

    try:
        tree = lxml_html.fromstring(html)
        tree.make_links_absolute(base_url)  # type: ignore[attr-defined]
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
