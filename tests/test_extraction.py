from pathlib import Path

import pytest

from spiderbox.extract.extractor import Extractor

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture()
def extractor() -> Extractor:
    return Extractor()


def _load(name: str) -> str:
    return (FIXTURES / name).read_text()


class TestTableExtraction:
    def test_simple_table(self, extractor: Extractor):
        html = _load("simple_table.html")
        tables = extractor.extract_tables(html)
        assert len(tables) == 1
        rows = tables[0]
        assert len(rows) == 5
        assert rows[0] == {"Name": "Alice", "Age": "30", "City": "Mumbai"}
        assert rows[4]["Name"] == "Eve"

    def test_correct_keys(self, extractor: Extractor):
        tables = extractor.extract_tables(_load("simple_table.html"))
        assert set(tables[0][0].keys()) == {"Name", "Age", "City"}

    def test_messy_table(self, extractor: Extractor):
        tables = extractor.extract_tables(_load("messy_table.html"))
        assert len(tables) == 1
        rows = tables[0]
        assert len(rows) >= 2

    def test_no_crash_on_messy(self, extractor: Extractor):
        tables = extractor.extract_tables(_load("messy_table.html"))
        for row in tables[0]:
            assert isinstance(row, dict)

    def test_empty_page_no_tables(self, extractor: Extractor):
        tables = extractor.extract_tables(_load("empty_page.html"))
        assert tables == []


class TestPatternExtraction:
    def test_product_count(self, extractor: Extractor):
        html = _load("product_listing.html")
        groups = extractor.extract_patterns(html)
        assert len(groups) >= 1
        total = sum(g["count"] for g in groups)
        assert total == 10

    def test_product_fields(self, extractor: Extractor):
        groups = extractor.extract_patterns(_load("product_listing.html"))
        item = groups[0]["items"][0]
        assert "title" in item
        assert "price" in item

    def test_empty_page_no_patterns(self, extractor: Extractor):
        groups = extractor.extract_patterns(_load("empty_page.html"))
        assert groups == []
