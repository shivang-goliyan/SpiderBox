from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Callable, Any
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
        return {
            k: v for k, v in vars(type(self)).items()
            if isinstance(v, Field)
        }

    def _select(self, tree: lxml_html.HtmlElement, fld: Field) -> list[str]:
        elements = []
        if fld.css:
            from lxml.cssselect import CSSSelector
            sel = CSSSelector(fld.css)
            elements = sel(tree)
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
