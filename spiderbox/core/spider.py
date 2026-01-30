from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

import scrapy
from scrapy.http import Response


class GenericSpider(scrapy.Spider):
    """Follows links up to max_depth, collects page HTML."""

    name = "spiderbox"

    custom_settings: dict[str, Any] = {  # type: ignore[assignment]
        "DOWNLOAD_HANDLERS": {
            "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
            "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
        },
        "TWISTED_REACTOR": "twisted.internet.asyncioreactor.AsyncioSelectorReactor",
        "REQUEST_FINGERPRINTER_IMPLEMENTATION": "2.7",
    }

    def __init__(
        self,
        start_url: str,
        max_depth: int = 1,
        use_playwright: bool = True,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.start_urls = [start_url]
        self.max_depth = max_depth
        self._use_playwright = use_playwright
        self._domain = urlparse(start_url).netloc
        self.collected: list[dict[str, Any]] = []

    def start_requests(self) -> Any:
        for url in self.start_urls:
            meta = {"playwright": True} if self._use_playwright else {}
            yield scrapy.Request(url, callback=self.parse, meta=meta)

    def parse(self, response: Response, **kwargs: Any) -> Any:
        self.collected.append(
            {
                "url": response.url,
                "html": response.text,
                "status": response.status,
            }
        )

        depth = response.meta.get("depth", 0)
        if depth >= self.max_depth:
            return

        for href in response.css("a::attr(href)").getall():
            abs_url = response.urljoin(href)
            if urlparse(abs_url).netloc == self._domain:
                meta = {"playwright": True} if self._use_playwright else {}
                yield scrapy.Request(abs_url, callback=self.parse, meta=meta)
