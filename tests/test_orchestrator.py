import asyncio
import json
from pathlib import Path
from unittest.mock import MagicMock, patch
from urllib.parse import urlparse

import pytest

from spiderbox.core.models import DetectionResult
from spiderbox.core.orchestrator import CrawlOrchestrator, _extract_links
from spiderbox.db.store import SpiderboxDB
from spiderbox.proxy.pool import ProxyPool

FIXTURES = Path(__file__).parent / "fixtures"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def _make_orchestrator(tmp_path: Path) -> CrawlOrchestrator:
    db = SpiderboxDB(db_path=tmp_path / "test.db")
    db.connect()
    db.init_tables()
    pool = ProxyPool(db)
    return CrawlOrchestrator(db, pool, {})


class TestExtractLinks:
    def test_same_domain_links(self):
        html = (
            '<html><body>'
            '<a href="https://example.com/page2">P2</a>'
            '<a href="https://other.com/nope">X</a>'
            '</body></html>'
        )
        links = _extract_links(html, "https://example.com/")
        assert "https://example.com/page2" in links
        assert not any("other.com" in l for l in links)

    def test_relative_links(self):
        html = '<html><body><a href="/docs">Docs</a></body></html>'
        links = _extract_links(html, "https://example.com/")
        assert "https://example.com/docs" in links

    def test_skips_fragments(self):
        html = '<html><body><a href="#top">Top</a><a href="/real">R</a></body></html>'
        links = _extract_links(html, "https://example.com/")
        assert len(links) == 1

    def test_skips_javascript(self):
        html = '<html><body><a href="javascript:void(0)">X</a></body></html>'
        assert _extract_links(html, "https://example.com/") == []

    def test_deduplicates(self):
        html = (
            '<html><body>'
            '<a href="/page">One</a><a href="/page">Two</a>'
            '</body></html>'
        )
        links = _extract_links(html, "https://example.com/")
        assert len(links) == 1

    def test_bad_html(self):
        assert _extract_links("", "https://example.com/") == []


class TestSinglePageCrawl:
    def test_fetches_one_page(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        mock_resp = MagicMock()
        mock_resp.text = "<html><body><h1>Hello</h1></body></html>"
        mock_resp.status_code = 200

        with patch("spiderbox.core.orchestrator.StealthSession") as MockSess:
            MockSess.return_value.get.return_value = mock_resp

            result = asyncio.run(orch.crawl(
                "https://example.com",
                depth=0,
                skip_detection=True,
                no_browser=True,
                no_rate_limit=True,
                output_dir=tmp_path / "out",
            ))

        assert result.page_count == 1
        assert result.domain == "example.com"
        assert result.stealth_level == "medium"

    def test_json_output_written(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        mock_resp = MagicMock()
        mock_resp.text = "<html><body>data</body></html>"
        mock_resp.status_code = 200

        with patch("spiderbox.core.orchestrator.StealthSession") as MockSess:
            MockSess.return_value.get.return_value = mock_resp

            asyncio.run(orch.crawl(
                "https://example.com",
                depth=0,
                skip_detection=True,
                no_browser=True,
                no_rate_limit=True,
                output_dir=tmp_path / "out",
            ))

        out_files = list((tmp_path / "out").glob("*.json"))
        assert len(out_files) == 1
        payload = json.loads(out_files[0].read_text())
        assert "metadata" in payload
        assert "results" in payload
