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
            "<html><body>"
            '<a href="https://example.com/page2">P2</a>'
            '<a href="https://other.com/nope">X</a>'
            "</body></html>"
        )
        links = _extract_links(html, "https://example.com/")
        assert "https://example.com/page2" in links
        assert not any("other.com" in lnk for lnk in links)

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
        html = '<html><body><a href="/page">One</a><a href="/page">Two</a></body></html>'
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

        with patch("spiderbox.core.orchestrator.StealthSession") as mock_sess:
            mock_sess.return_value.get.return_value = mock_resp

            result = asyncio.run(
                orch.crawl(
                    "https://example.com",
                    depth=0,
                    skip_detection=True,
                    no_browser=True,
                    no_rate_limit=True,
                    output_dir=tmp_path / "out",
                )
            )

        assert result.page_count == 1
        assert result.domain == "example.com"
        assert result.stealth_level == "medium"

    def test_json_output_written(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        mock_resp = MagicMock()
        mock_resp.text = "<html><body>data</body></html>"
        mock_resp.status_code = 200

        with patch("spiderbox.core.orchestrator.StealthSession") as mock_sess:
            mock_sess.return_value.get.return_value = mock_resp

            asyncio.run(
                orch.crawl(
                    "https://example.com",
                    depth=0,
                    skip_detection=True,
                    no_browser=True,
                    no_rate_limit=True,
                    output_dir=tmp_path / "out",
                )
            )

        out_files = list((tmp_path / "out").glob("*.json"))
        assert len(out_files) == 1
        payload = json.loads(out_files[0].read_text())
        assert "metadata" in payload
        assert "results" in payload


class TestDepthCrawl:
    def _mock_get(self, url, **kwargs):
        resp = MagicMock()
        resp.status_code = 200
        path = urlparse(url).path or "/"

        pages = {
            "/": _fixture("mock_index.html"),
            "/products": _fixture("mock_products.html"),
            "/about": _fixture("mock_about.html"),
        }
        resp.text = pages.get(path, "<html><body>404</body></html>")
        return resp

    def test_collects_all_pages(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        with patch("spiderbox.core.orchestrator.StealthSession") as mock_sess:
            mock_sess.return_value.get = self._mock_get

            result = asyncio.run(
                orch.crawl(
                    "https://mocksite.com/",
                    depth=2,
                    skip_detection=True,
                    no_browser=True,
                    no_rate_limit=True,
                    output_dir=tmp_path / "out",
                )
            )

        assert result.page_count == 3
        assert result.domain == "mocksite.com"

    def test_output_contains_all(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        with patch("spiderbox.core.orchestrator.StealthSession") as mock_sess:
            mock_sess.return_value.get = self._mock_get

            asyncio.run(
                orch.crawl(
                    "https://mocksite.com/",
                    depth=2,
                    skip_detection=True,
                    no_browser=True,
                    no_rate_limit=True,
                    output_dir=tmp_path / "out",
                )
            )

        out_files = list((tmp_path / "out").glob("*.json"))
        payload = json.loads(out_files[0].read_text())

        assert len(payload["results"]) == 3
        urls = [r["source_url"] for r in payload["results"]]
        assert any("/products" in u for u in urls)
        assert any("/about" in u for u in urls)

    def test_extracts_tables(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        with patch("spiderbox.core.orchestrator.StealthSession") as mock_sess:
            mock_sess.return_value.get = self._mock_get

            asyncio.run(
                orch.crawl(
                    "https://mocksite.com/",
                    depth=1,
                    skip_detection=True,
                    no_browser=True,
                    no_rate_limit=True,
                    output_dir=tmp_path / "out",
                )
            )

        payload = json.loads(list((tmp_path / "out").glob("*.json"))[0].read_text())
        products = [r for r in payload["results"] if "/products" in r.get("source_url", "")]
        assert len(products) == 1
        assert "tables" in products[0]
        assert products[0]["tables"][0][0]["Name"] == "Widget A"


class TestDepthZero:
    def test_no_link_following(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        mock_resp = MagicMock()
        mock_resp.text = _fixture("mock_index.html")
        mock_resp.status_code = 200

        with patch("spiderbox.core.orchestrator.StealthSession") as mock_sess:
            mock_sess.return_value.get.return_value = mock_resp

            result = asyncio.run(
                orch.crawl(
                    "https://mocksite.com/",
                    depth=0,
                    skip_detection=True,
                    no_browser=True,
                    no_rate_limit=True,
                    output_dir=tmp_path / "out",
                )
            )

        assert result.page_count == 1
        mock_sess.return_value.get.assert_called_once()


class TestDetectionIntegration:
    def test_detection_affects_metadata(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        cf_result = DetectionResult(
            system="cloudflare",
            confidence=0.92,
            version="v2",
        )
        mock_resp = MagicMock()
        mock_resp.text = "<html><body>ok</body></html>"
        mock_resp.status_code = 200

        with (
            patch("spiderbox.core.orchestrator.StealthSession") as mock_sess,
            patch.object(orch._detector, "probe", return_value=cf_result),
        ):
            mock_sess.return_value.get.return_value = mock_resp

            result = asyncio.run(
                orch.crawl(
                    "https://cf-site.com",
                    depth=0,
                    stealth_level="low",
                    no_browser=True,
                    no_rate_limit=True,
                    output_dir=tmp_path / "out",
                )
            )

        assert result.detection_system == "cloudflare"

    def test_skip_detection(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        mock_resp = MagicMock()
        mock_resp.text = "<html><body>ok</body></html>"
        mock_resp.status_code = 200

        with (
            patch("spiderbox.core.orchestrator.StealthSession") as mock_sess,
            patch.object(orch._detector, "probe") as mock_probe,
        ):
            mock_sess.return_value.get.return_value = mock_resp

            result = asyncio.run(
                orch.crawl(
                    "https://example.com",
                    depth=0,
                    skip_detection=True,
                    no_browser=True,
                    no_rate_limit=True,
                    output_dir=tmp_path / "out",
                )
            )

        mock_probe.assert_not_called()
        assert result.detection_system is None


class TestSQLiteOutput:
    def test_saves_to_db(self, tmp_path):
        db = SpiderboxDB(db_path=tmp_path / "test.db")
        db.connect()
        db.init_tables()
        pool = ProxyPool(db)
        orch = CrawlOrchestrator(db, pool, {})

        mock_resp = MagicMock()
        mock_resp.text = "<html><body>content</body></html>"
        mock_resp.status_code = 200

        with patch("spiderbox.core.orchestrator.StealthSession") as mock_sess:
            mock_sess.return_value.get.return_value = mock_resp

            asyncio.run(
                orch.crawl(
                    "https://example.com",
                    depth=0,
                    output_format="sqlite",
                    skip_detection=True,
                    no_browser=True,
                    no_rate_limit=True,
                    output_dir=tmp_path,
                )
            )

        row = db.fetchone("SELECT * FROM scrape_results WHERE domain = ?", ("example.com",))
        assert row is not None
        assert row["stealth_level"] == "medium"
        assert row["domain"] == "example.com"


class TestCSVOutput:
    def test_csv_written(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        mock_resp = MagicMock()
        mock_resp.text = "<html><body><p>hello</p></body></html>"
        mock_resp.status_code = 200

        with patch("spiderbox.core.orchestrator.StealthSession") as mock_sess:
            mock_sess.return_value.get.return_value = mock_resp

            asyncio.run(
                orch.crawl(
                    "https://example.com",
                    depth=0,
                    output_format="csv",
                    skip_detection=True,
                    no_browser=True,
                    no_rate_limit=True,
                    output_dir=tmp_path / "out",
                )
            )

        csv_files = list((tmp_path / "out").glob("*.csv"))
        assert len(csv_files) == 1


class TestProgressCallback:
    def test_callback_called(self, tmp_path):
        orch = _make_orchestrator(tmp_path)
        statuses = []

        def on_progress(status, pages):
            statuses.append((status, pages))

        mock_resp = MagicMock()
        mock_resp.text = "<html><body>ok</body></html>"
        mock_resp.status_code = 200

        with patch("spiderbox.core.orchestrator.StealthSession") as mock_sess:
            mock_sess.return_value.get.return_value = mock_resp

            asyncio.run(
                orch.crawl(
                    "https://example.com",
                    depth=0,
                    skip_detection=True,
                    no_browser=True,
                    no_rate_limit=True,
                    output_dir=tmp_path / "out",
                    on_progress=on_progress,
                )
            )

        status_names = [s[0] for s in statuses]
        assert "scraping" in status_names
        assert "done" in status_names


class TestErrorHandling:
    def test_bad_url_raises(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        with pytest.raises(Exception, match="can't parse domain"):
            asyncio.run(
                orch.crawl(
                    "not-a-url",
                    skip_detection=True,
                    no_browser=True,
                    output_dir=tmp_path / "out",
                )
            )

    def test_start_url_failure(self, tmp_path):
        orch = _make_orchestrator(tmp_path)

        with patch("spiderbox.core.orchestrator.StealthSession") as mock_sess:
            mock_sess.return_value.get.side_effect = ConnectionError("refused")

            with pytest.raises(Exception, match="couldn't fetch start url"):
                asyncio.run(
                    orch.crawl(
                        "https://down-site.com",
                        depth=0,
                        skip_detection=True,
                        no_browser=True,
                        output_dir=tmp_path / "out",
                    )
                )
