from spiderbox.core.orchestrator import _extract_links


class TestExtractLinks:
    def test_same_domain_links(self):
        html = (
            '<html><body>'
            '<a href="https://example.com/page2">P2</a>'
            '<a href="https://other.com/nope">X</a>'
            '</body></html>'
        )
        links = _extract_links(html, "https://example.com/")
        assert "https://example.com/page2" in links
        assert not any("other.com" in l for l in links)

    def test_relative_links(self):
        html = '<html><body><a href="/docs">Docs</a></body></html>'
        links = _extract_links(html, "https://example.com/")
        assert "https://example.com/docs" in links

    def test_skips_fragments(self):
        html = '<html><body><a href="#top">Top</a><a href="/real">R</a></body></html>'
        links = _extract_links(html, "https://example.com/")
        assert len(links) == 1

    def test_skips_javascript(self):
        html = '<html><body><a href="javascript:void(0)">X</a></body></html>'
        assert _extract_links(html, "https://example.com/") == []

    def test_deduplicates(self):
        html = (
            '<html><body>'
            '<a href="/page">One</a><a href="/page">Two</a>'
            '</body></html>'
        )
        links = _extract_links(html, "https://example.com/")
        assert len(links) == 1

    def test_bad_html(self):
        assert _extract_links("", "https://example.com/") == []
