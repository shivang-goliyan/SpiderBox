from __future__ import annotations

from urllib.parse import urlparse

from lxml import html as lxml_html


def _extract_links(html: str, base_url: str) -> list[str]:
    base_parsed = urlparse(base_url)
    base_domain = base_parsed.netloc
    base_clean = f"{base_parsed.scheme}://{base_domain}{base_parsed.path}"

    try:
        tree = lxml_html.fromstring(html)
        tree.make_links_absolute(base_url)
    except Exception:
        return []

    seen: dict[str, None] = {}
    for el in tree.cssselect("a[href]"):
        href = el.get("href", "")
        if not href or href.startswith(("#", "javascript:", "mailto:")):
            continue

        parsed = urlparse(href)
        if parsed.netloc != base_domain:
            continue
        if parsed.scheme not in ("http", "https"):
            continue

        clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        if parsed.query:
            clean += f"?{parsed.query}"
        if clean == base_clean:
            continue
        seen[clean] = None

    return list(seen)
