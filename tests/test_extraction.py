from pathlib import Path

import pytest

from spiderbox.extract.extractor import Extractor
from spiderbox.extract.processors import strip_currency, strip_whitespace, to_float
from spiderbox.extract.schema import Field, Spider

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


class TestSchemaExtraction:
    def test_custom_spider(self, extractor: Extractor):
        class ProductSpider(Spider):
            name = "products"
            title = Field(css=".product-card h3")
            price = Field(
                css=".product-card .price",
                processors=[strip_whitespace, strip_currency, to_float],
            )
            link = Field(css=".product-card a", attr="href")

        spider = ProductSpider()
        html = _load("product_listing.html")
        rows = extractor.extract_with_schema(html, spider)
        assert len(rows) == 10
        assert rows[0]["title"] == "Wireless Mouse"
        assert rows[0]["price"] == 29.99
        assert rows[0]["link"] == "/products/mouse"

    def test_schema_on_empty(self, extractor: Extractor):
        class EmptySpider(Spider):
            name = "empty"
            title = Field(css="h1.nonexistent")

        rows = extractor.extract_with_schema(_load("empty_page.html"), EmptySpider())
        assert rows == []

    def test_xpath_selector(self, extractor: Extractor):
        class TableSpider(Spider):
            name = "table"
            names = Field(xpath="//table//td[1]")

        rows = extractor.extract_with_schema(_load("simple_table.html"), TableSpider())
        assert len(rows) == 5
        assert rows[0]["names"] == "Alice"


class TestAutoExtract:
    def test_table_page(self, extractor: Extractor):
        result = extractor.auto_extract(_load("simple_table.html"))
        assert "tables" in result
        assert "text" in result
        assert len(result["tables"]) == 1

    def test_product_page(self, extractor: Extractor):
        result = extractor.auto_extract(_load("product_listing.html"))
        assert "patterns" in result
        assert result["patterns"]

    def test_empty_fallback(self, extractor: Extractor):
        result = extractor.auto_extract(_load("empty_page.html"))
        assert "text" in result
        assert "tables" not in result
        assert "patterns" not in result


class TestFieldValidation:
    def test_no_selector_raises(self):
        with pytest.raises(ValueError):
            Field()

    def test_css_only(self):
        f = Field(css="div.item")
        assert f.css == "div.item"
