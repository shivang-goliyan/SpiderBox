import json
from pathlib import Path

import pytest

from spiderbox.core.models import ScrapeMetadata
from spiderbox.output.writer import (
    JSONWriter,
)


@pytest.fixture()
def sample_data() -> list[dict]:
    return [
        {"title": "Widget A", "price": "29.99", "stock": "142"},
        {"title": "Widget B", "price": "14.50", "stock": "8"},
        {"title": 'Has "quotes", commas\nand newlines', "price": "0.99", "stock": "1"},
    ]


@pytest.fixture()
def meta() -> ScrapeMetadata:
    return ScrapeMetadata(
        url="https://shop.example.com/products",
        domain="shop.example.com",
        detection_system="cloudflare",
        proxy_id=3,
        stealth_level="high",
        duration_ms=1872,
        status_code=200,
    )


class TestJSONWriter:
    def test_valid_json_structure(self, tmp_path, sample_data, meta):
        writer = JSONWriter()
        out = writer.write(sample_data, meta, tmp_path)

        payload = json.loads(out.read_text())
        assert "metadata" in payload
        assert "results" in payload
        assert "extracted_at" in payload
        assert len(payload["results"]) == 3

    def test_metadata_fields(self, tmp_path, sample_data, meta):
        writer = JSONWriter()
        out = writer.write(sample_data, meta, tmp_path)

        m = json.loads(out.read_text())["metadata"]
        assert m["url"] == meta.url
        assert m["domain"] == meta.domain
        assert m["status_code"] == 200

    def test_empty_results(self, tmp_path, meta):
        writer = JSONWriter()
        out = writer.write([], meta, tmp_path)

        payload = json.loads(out.read_text())
        assert payload["results"] == []
