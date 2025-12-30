from __future__ import annotations

import logging

from lxml import html as lxml_html
from lxml.html import HtmlElement

from spiderbox.core.exceptions import ExtractionError

log = logging.getLogger(__name__)


class Extractor:

    def extract_tables(self, html: str) -> list[list[dict[str, str]]]:
        try:
            tree = lxml_html.fromstring(html)
        except Exception as exc:
            raise ExtractionError(f"couldn't parse html: {exc}") from exc

        tables = tree.cssselect("table")
        extracted = []

        for table in tables:
            # skip tables nested inside another table
            parent = table.getparent()
            while parent is not None:
                if parent.tag == "table":
                    break
                parent = parent.getparent()
            else:
                rows = self._parse_table(table)
                if rows:
                    extracted.append(rows)

        return extracted

    def _parse_table(self, table: HtmlElement) -> list[dict[str, str]]:
        header_els = table.cssselect("thead th")
        if not header_els:
            header_els = table.cssselect("tr:first-child th")

        headers = [h.text_content().strip() for h in header_els]

        body_rows = table.cssselect("tbody tr")
        if not body_rows:
            all_rows = table.cssselect("tr")
            body_rows = all_rows[1:] if headers and all_rows else all_rows

        result = []
        for tr in body_rows:
            cells = tr.cssselect("td")
            if not cells:
                continue

            values = [c.text_content().strip() for c in cells]

            if not headers:
                headers = [str(i) for i in range(len(values))]

            row = {}
            for idx, val in enumerate(values):
                key = headers[idx] if idx < len(headers) else str(idx)
                row[key] = val
            result.append(row)

        return result
