from __future__ import annotations

import logging
from typing import Any

from scrapy import signals
from scrapy.http import Request, Response

log = logging.getLogger(__name__)


class StealthMiddleware:
    """Injects stealth config into Playwright-bound Scrapy requests.

    Reads stealth_config from the spider instance (set by the orchestrator
    or manually) and applies user-agent + playwright context options.
    """

    @classmethod
    def from_crawler(cls, crawler: Any) -> StealthMiddleware:
        mw = cls()
        crawler.signals.connect(mw._spider_opened, signal=signals.spider_opened)
        return mw

    def _spider_opened(self, spider: Any) -> None:
        if hasattr(spider, "stealth_config"):
            log.debug("stealth middleware active for %s", spider.name)

    def process_request(self, request: Request, spider: Any) -> None:
        config: dict[str, Any] | None = getattr(spider, "stealth_config", None)
        if not config:
            return

        request.meta.setdefault("playwright", True)

        ua = config.get("user_agent")
        if ua:
            request.headers[b"User-Agent"] = ua.encode()

        launch_args = config.get("launch_args", [])
        if launch_args:
            request.meta.setdefault("playwright_context_kwargs", {})
            # context-level args go through context kwargs, not launch args

        init_scripts = config.get("init_scripts", [])
        if init_scripts:
            request.meta["playwright_context_kwargs"] = {
                **(request.meta.get("playwright_context_kwargs") or {}),
                "init_scripts": init_scripts,
            }

    def process_response(
        self,
        request: Request,
        response: Response,
        spider: Any,
    ) -> Response:
        return response
