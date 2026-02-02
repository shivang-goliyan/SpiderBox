import json
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest

from spiderbox.core.exceptions import DetectionError
from spiderbox.core.models import DetectionResult
from spiderbox.db.store import SpiderboxDB
from spiderbox.detect.engine import DetectionEngine

FIXTURES = Path(__file__).parent / "fixtures"


def _read_fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def _mock_response(
    headers: dict[str, str] | None = None,
    cookies: dict[str, str] | None = None,
    body: str = "",
    status_code: int = 200,
    url: str = "https://example.com",
) -> httpx.Response:
    request = httpx.Request("GET", url)
    resp = httpx.Response(
        status_code=status_code,
        headers=headers or {},
        text=body,
        request=request,
    )
    if cookies:
        jar = httpx.Cookies()
        for k, v in cookies.items():
            jar.set(k, v)
        resp._cookies = jar  # noqa: SLF001
    return resp


def _make_engine(tmp_path: Path) -> DetectionEngine:
    db = SpiderboxDB(db_path=tmp_path / "test.db")
    db.connect()
    db.init_tables()
    return DetectionEngine(db)


class TestCloudflareDetection:
    def test_headers_and_body(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        body = _read_fixture("cloudflare_challenge.html")
        resp = _mock_response(
            headers={
                "cf-ray": "8abc123-LAX",
                "server": "cloudflare",
                "content-type": "text/html",
            },
            cookies={"__cf_bm": "abc", "cf_clearance": "xyz"},
            body=body,
        )
        with patch("spiderbox.detect.engine.httpx.get", return_value=resp):
            result = engine.probe("https://example.com")

        assert result.system == "cloudflare"
        assert result.confidence > 0.8
        assert result.version == "v2"

    def test_partial_signals(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        resp = _mock_response(
            headers={
                "cf-ray": "123",
                "server": "cloudflare",
                "content-type": "text/html",
            },
            cookies={"__cf_bm": "abc"},
            body="<html><a href='/cdn-cgi/test'>test</a></html>",
        )
        with patch("spiderbox.detect.engine.httpx.get", return_value=resp):
            result = engine.probe("https://partial-cf.com")

        assert result.system == "cloudflare"
        assert 0.3 < result.confidence < 0.7


class TestDataDomeDetection:
    def test_full_signals(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        fixture = json.loads(_read_fixture("datadome_response_headers.json"))
        resp = _mock_response(
            headers=fixture["headers"],
            cookies=fixture["cookies"],
            body=fixture["body"],
        )
        with patch("spiderbox.detect.engine.httpx.get", return_value=resp):
            result = engine.probe("https://datadome-site.com")

        assert result.system == "datadome"
        assert result.confidence > 0.8


class TestPerimeterXDetection:
    def test_full_signals(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        body = _read_fixture("perimeterx_response.html")
        resp = _mock_response(
            headers={
                "x-px-mid": "abc",
                "content-type": "text/html",
            },
            cookies={"_px": "1", "_pxhd": "hash123"},
            body=body,
        )
        with patch("spiderbox.detect.engine.httpx.get", return_value=resp):
            result = engine.probe("https://px-site.com")

        assert result.system == "perimeterx"
        assert result.confidence > 0.8


class TestAkamaiDetection:
    def test_full_signals(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        body = _read_fixture("akamai_response.html")
        resp = _mock_response(
            headers={
                "x-akamai-transformed": "9 - 0 pmb=mRUM,2",
                "content-type": "text/html",
            },
            cookies={"ak_bmsc": "sensor123", "bm_sz": "sz123", "_abck": "ack123"},
            body=body,
        )
        with patch("spiderbox.detect.engine.httpx.get", return_value=resp):
            result = engine.probe("https://akamai-site.com")

        assert result.system == "akamai"
        assert result.confidence > 0.7


class TestCleanPage:
    def test_no_detection(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        body = _read_fixture("clean_page.html")
        resp = _mock_response(
            headers={"server": "nginx", "content-type": "text/html"},
            body=body,
        )
        with patch("spiderbox.detect.engine.httpx.get", return_value=resp):
            result = engine.probe("https://clean-site.com")

        assert result.system == "none"
        assert result.confidence == 0.0


class TestCaching:
    def test_cache_hit(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        body = _read_fixture("cloudflare_challenge.html")
        resp = _mock_response(
            headers={
                "cf-ray": "abc",
                "server": "cloudflare",
                "content-type": "text/html",
            },
            cookies={"__cf_bm": "x"},
            body=body,
        )
        with patch("spiderbox.detect.engine.httpx.get", return_value=resp) as mock_get:
            first = engine.probe("https://cached-site.com")
            second = engine.probe("https://cached-site.com")

        assert mock_get.call_count == 1
        assert first.system == second.system
        assert first.confidence == second.confidence

    def test_skip_cache(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        resp = _mock_response(
            headers={"server": "nginx", "content-type": "text/html"},
            body="<html></html>",
        )
        with patch("spiderbox.detect.engine.httpx.get", return_value=resp) as mock_get:
            engine.probe("https://skip-cache.com")
            engine.probe("https://skip-cache.com", skip_cache=True)

        assert mock_get.call_count == 2

    def test_cache_expiry(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        resp = _mock_response(
            headers={
                "cf-ray": "abc",
                "server": "cloudflare",
                "content-type": "text/html",
            },
            body="<html>/cdn-cgi/</html>",
        )

        with patch("spiderbox.detect.engine.httpx.get", return_value=resp) as mock_get:
            engine.probe("https://expiry-test.com")

            # manually expire the cache entry
            engine._db.execute(
                "UPDATE detection_cache SET expires_at = ? WHERE domain = ?",
                ("2020-01-01T00:00:00", "expiry-test.com"),
            )
            engine._db.commit()

            engine.probe("https://expiry-test.com")

        assert mock_get.call_count == 2


class TestLowConfidence:
    def test_below_threshold(self, tmp_path: Path) -> None:
        """Weak signals shouldn't trigger detection."""
        engine = _make_engine(tmp_path)
        resp = _mock_response(
            headers={"cf-cache-status": "HIT", "content-type": "text/html"},
            body="<html>just a cdn, not protection</html>",
        )
        with patch("spiderbox.detect.engine.httpx.get", return_value=resp):
            result = engine.probe("https://weak-signals.com")

        assert result.system == "none"


class TestEdgeCases:
    def test_bad_url(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        with pytest.raises(DetectionError, match="couldn't parse domain"):
            engine.probe("not-a-url")

    def test_http_error(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        with (
            patch(
                "spiderbox.detect.engine.httpx.get",
                side_effect=httpx.ConnectError("connection refused"),
            ),
            pytest.raises(DetectionError, match="probe request failed"),
        ):
            engine.probe("https://down-site.com")

    def test_evasion_profile(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        result = DetectionResult(system="cloudflare", confidence=0.9)
        profile = engine.get_evasion_profile(result)
        assert profile.stealth_level == "high"
        assert profile.require_browser is True

    def test_evasion_none(self, tmp_path: Path) -> None:
        engine = _make_engine(tmp_path)
        result = DetectionResult(system="none", confidence=0.0)
        profile = engine.get_evasion_profile(result)
        assert profile.stealth_level == "low"
        assert profile.require_browser is False
