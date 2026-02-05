from __future__ import annotations

import logging
import re
from typing import Any

from lxml import html as lxml_html
from lxml.html import HtmlElement

from spiderbox.core.exceptions import ExtractionError
from spiderbox.extract.schema import Spider

log = logging.getLogger(__name__)


class Extractor:
    def auto_extract(self, html: str) -> dict[str, Any]:
        """Try tables first, then repeating patterns, then raw text."""
        result: dict[str, Any] = {}

        tables = self.extract_tables(html)
        if tables:
            result["tables"] = tables

        patterns = self.extract_patterns(html)
        if patterns:
            result["patterns"] = patterns

        # always include text fallback
        try:
            tree = lxml_html.fromstring(html)
            body = tree.find(".//body")
            target = body if body is not None else tree
            text = target.text_content().strip()  # type: ignore[attr-defined]
            text = re.sub(r"\n{3,}", "\n\n", text)
        except Exception:
            text = ""
        result["text"] = text

        return result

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

    # TODO: add support for extracting from definition lists (<dl>)
    def extract_patterns(self, html: str, min_repetitions: int = 3) -> list[dict[str, Any]]:
        try:
            tree = lxml_html.fromstring(html)
        except Exception:
            return []

        groups = self._find_repeating_groups(tree, min_repetitions)
        results = []

        for group in groups:
            items = []
            for element in group:
                item = self._extract_item_fields(element)
                if item:
                    items.append(item)
            if items:
                results.append({"count": len(items), "items": items})

        return results

    def _find_repeating_groups(self, tree: HtmlElement, min_reps: int) -> list[list[HtmlElement]]:
        groups: list[list[HtmlElement]] = []
        seen_elements: set[int] = set()

        for parent in tree.iter():
            if not len(parent):
                continue

            sig_children: dict[str, list[HtmlElement]] = {}
            for child in parent:
                if not isinstance(child, HtmlElement):
                    continue
                sig = self._element_signature(child)
                if sig:
                    sig_children.setdefault(sig, []).append(child)

            for _sig, children in sig_children.items():
                if len(children) >= min_reps:
                    ids = tuple(id(c) for c in children)
                    if any(i in seen_elements for i in ids):
                        continue
                    seen_elements.update(ids)
                    groups.append(children)

        return groups

    def _element_signature(self, el: HtmlElement) -> str:
        """Tag + classes, gives us a structural fingerprint."""
        classes = sorted(el.get("class", "").split())
        return f"{el.tag}|{'_'.join(classes)}" if classes else el.tag

    def _extract_item_fields(self, element: HtmlElement) -> dict[str, str]:
        fields: dict[str, str] = {}

        # grab text from headings and paragraphs
        for tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            found = element.cssselect(tag)
            if found:
                fields["title"] = found[0].text_content().strip()
                break

        # price-like spans
        for el in element.cssselect("span, .price, [class*=price]"):
            txt = el.text_content().strip()
            if re.match(r"^[\$£€¥₹]?\s*[\d,]+\.?\d*$", txt):
                fields["price"] = txt
                break

        imgs = element.cssselect("img")
        if imgs:
            fields["image"] = imgs[0].get("src", "")

        links = element.cssselect("a[href]")
        if links:
            fields["link"] = links[0].get("href", "")

        if "title" not in fields:
            # fallback: grab the first substantial text node
            for child in element:
                if isinstance(child, HtmlElement):
                    t = child.text_content().strip()
                    if len(t) > 2:
                        fields["title"] = t
                        break

        return fields

    def extract_with_schema(self, html: str, spider: Spider) -> list[dict[str, Any]]:
        """Apply a Spider's field definitions to HTML."""
        return spider.parse(html)
