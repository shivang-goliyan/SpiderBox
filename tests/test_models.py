from spiderbox.core.models import DetectionResult, EvasionProfile, ProxyEntry, ScrapeMetadata


def test_detection_result_defaults():
    r = DetectionResult(system="cloudflare", confidence=0.92)
    assert r.version is None
    assert r.raw_signals == {}


def test_evasion_profile_flags():
    p = EvasionProfile(
        stealth_level="high",
        require_browser=True,
        tls_rotation=True,
        min_delay_ms=1500,
        proxy_type="residential",
    )
    assert not p.canvas_spoofing
    assert p.stealth_level == "high"


def test_proxy_entry_active():
    e = ProxyEntry(id=1, url="http://x:8080", protocol="http", host="x", port=8080)
    assert e.active is True


def test_scrape_metadata():
    m = ScrapeMetadata(
        url="https://example.com",
        domain="example.com",
        detection_system=None,
        proxy_id=None,
        stealth_level="low",
        duration_ms=450,
    )
    assert m.status_code is None
