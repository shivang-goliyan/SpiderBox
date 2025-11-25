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
