import csv
import json
from pathlib import Path

import pytest

from spiderbox.core.models import ScrapeMetadata
from spiderbox.db.store import SpiderboxDB
from spiderbox.output.writer import (
    CSVWriter,
    JSONWriter,
    SQLiteWriter,
    get_writer,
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


class TestCSVWriter:
    def test_headers_and_rows(self, tmp_path, sample_data, meta):
        writer = CSVWriter()
        out = writer.write(sample_data, meta, tmp_path)

        lines = out.read_text().splitlines()
        data_lines = [l for l in lines if not l.startswith("#")]

        reader = csv.DictReader(data_lines, quoting=csv.QUOTE_ALL)
        rows = list(reader)
        assert len(rows) == 3
        assert rows[0]["title"] == "Widget A"
        assert rows[0]["price"] == "29.99"

    def test_special_chars(self, tmp_path, sample_data, meta):
        """Commas, quotes, newlines."""
        writer = CSVWriter()
        out = writer.write(sample_data, meta, tmp_path)

        lines = out.read_text().splitlines()
        data_lines = [l for l in lines if not l.startswith("#")]
        reader = csv.DictReader(data_lines, quoting=csv.QUOTE_ALL)
        rows = list(reader)
        assert '"' + "quotes" + '"' in rows[2]["title"]

    def test_metadata_comments(self, tmp_path, sample_data, meta):
        writer = CSVWriter()
        out = writer.write(sample_data, meta, tmp_path)

        comment_lines = [l for l in out.read_text().splitlines() if l.startswith("#")]
        keys_in_comments = [l.split(":")[0].lstrip("# ") for l in comment_lines]
        assert "url" in keys_in_comments
        assert "domain" in keys_in_comments

    def test_empty_results(self, tmp_path, meta):
        writer = CSVWriter()
        out = writer.write([], meta, tmp_path)

        lines = out.read_text().splitlines()
        non_comment = [l for l in lines if not l.startswith("#")]
        assert non_comment == []


class TestSQLiteWriter:
    @pytest.fixture()
    def db_meta(self) -> ScrapeMetadata:
        return ScrapeMetadata(
            url="https://shop.example.com/products",
            domain="shop.example.com",
            detection_system="cloudflare",
            proxy_id=None,
            stealth_level="high",
            duration_ms=1872,
            status_code=200,
        )

    def test_insert_and_query(self, tmp_db, sample_data, db_meta):
        writer = SQLiteWriter(tmp_db)
        writer.write(sample_data, db_meta, Path("."))

        row = tmp_db.fetchone(
            "SELECT * FROM scrape_results WHERE domain = ?",
            ("shop.example.com",),
        )
        assert row is not None
        assert row["url"] == db_meta.url
        assert row["status_code"] == 200
        assert row["stealth_level"] == "high"

    def test_extracted_data_json(self, tmp_db, sample_data, db_meta):
        writer = SQLiteWriter(tmp_db)
        writer.write(sample_data, db_meta, Path("."))

        row = tmp_db.fetchone("SELECT extracted_data FROM scrape_results")
        parsed = json.loads(row["extracted_data"])
        assert len(parsed) == 3
        assert parsed[0]["title"] == "Widget A"


class TestGetWriter:
    def test_json_factory(self):
        w = get_writer("json")
        assert isinstance(w, JSONWriter)

    def test_csv_factory(self):
        w = get_writer("csv")
        assert isinstance(w, CSVWriter)

    def test_sqlite_factory(self, tmp_db):
        w = get_writer("sqlite", db=tmp_db)
        assert isinstance(w, SQLiteWriter)

    def test_sqlite_no_db(self):
        with pytest.raises(ValueError, match="requires a db"):
            get_writer("sqlite")

    def test_unknown_format(self):
        with pytest.raises(ValueError, match="unknown"):
            get_writer("parquet")
