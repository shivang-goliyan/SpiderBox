from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from lxml import html as lxml_html

log = logging.getLogger(__name__)


@dataclass
class Field:
    css: str | None = None
    xpath: str | None = None
    attr: str | None = None
    processors: list[Callable[[Any], Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        if not self.css and not self.xpath:
            raise ValueError("Field needs at least one selector (css or xpath)")


class Spider:
    name: str = ""
    start_urls: list[str] = []

    def get_fields(self) -> dict[str, Field]:
        return {k: v for k, v in vars(type(self)).items() if isinstance(v, Field)}

    def parse(self, response: str) -> list[dict[str, Any]]:
        """Apply field selectors to raw HTML, return extracted rows."""
        tree = lxml_html.fromstring(response)
        fields = self.get_fields()

        if not fields:
            return []

        raw: dict[str, list[str]] = {}
        for name, fld in fields.items():
            raw[name] = self._select(tree, fld)

        max_len = max((len(v) for v in raw.values()), default=0)
        if max_len == 0:
            return []

        results = []
        for i in range(max_len):
            row: dict[str, Any] = {}
            for name, fld in fields.items():
                vals = raw[name]
                value = vals[i] if i < len(vals) else None
                for proc in fld.processors:
                    if value is not None:
                        value = proc(value)
                row[name] = value
            results.append(row)

        return results

    def _select(self, tree: lxml_html.HtmlElement, fld: Field) -> list[str]:
        elements: list[Any] = []
        if fld.css:
            from lxml.cssselect import CSSSelector

            sel = CSSSelector(fld.css)
            elements = list(sel(tree))  # type: ignore[arg-type]
        elif fld.xpath:
            elements = tree.xpath(fld.xpath)

        out = []
        for el in elements:
            if isinstance(el, str):
                out.append(el)
            elif fld.attr:
                val = el.get(fld.attr, "")
                out.append(val)
            else:
                out.append(el.text_content().strip())
        return out
