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
