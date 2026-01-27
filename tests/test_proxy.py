from collections import Counter
from datetime import datetime, timedelta

import pytest

from spiderbox.core.exceptions import ProxyError
from spiderbox.proxy.pool import ProxyPool


@pytest.fixture()
def pool(tmp_db):
    return ProxyPool(tmp_db)


class TestAddParse:
    def test_http_proxy(self, pool):
        entry = pool.add("http://10.0.0.1:8080")
        assert entry.host == "10.0.0.1"
        assert entry.port == 8080
        assert entry.protocol == "http"
        assert entry.active is True

    def test_socks5_proxy(self, pool):
        entry = pool.add("socks5://proxy.local:1080")
        assert entry.protocol == "socks5"
        assert entry.host == "proxy.local"
        assert entry.port == 1080

    def test_auth_proxy(self, pool):
        entry = pool.add("http://user:pass@10.0.0.1:3128")
        assert entry.host == "10.0.0.1"
        assert entry.port == 3128
        row = pool.db.fetchone("SELECT requires_auth FROM proxies WHERE id = ?", (entry.id,))
        assert row["requires_auth"] == 1

    def test_bad_protocol(self, pool):
        with pytest.raises(ProxyError, match="unsupported protocol"):
            pool.add("ftp://10.0.0.1:21")

    def test_missing_port(self, pool):
        with pytest.raises(ProxyError):
            pool.add("http://10.0.0.1")

    def test_duplicate(self, pool):
        pool.add("http://10.0.0.1:8080")
        with pytest.raises(ProxyError, match="already exists"):
            pool.add("http://10.0.0.1:8080")


class TestScoring:
    def test_fresh_proxy(self, pool):
        """Default score for new domain"""
        entry = pool.add("http://10.0.0.1:8080")
        health = pool.db.fetchone(
            "SELECT * FROM proxy_health WHERE proxy_id = ? AND domain = ?",
            (entry.id, "test.com"),
        )
        assert health is None

    def test_all_successes(self, pool):
        entry = pool.add("http://10.0.0.1:8080")
        for _ in range(10):
            pool.report_success(entry.id, "test.com", 200)
        health = pool.db.fetchone(
            "SELECT * FROM proxy_health WHERE proxy_id = ? AND domain = ?",
            (entry.id, "test.com"),
        )
        score = pool._calculate_score(health)
        assert score > 0.7

    def test_all_failures(self, pool):
        entry = pool.add("http://10.0.0.1:8080")
        for _ in range(10):
            pool.report_failure(entry.id, "test.com", "timeout")
        health = pool.db.fetchone(
            "SELECT * FROM proxy_health WHERE proxy_id = ? AND domain = ?",
            (entry.id, "test.com"),
        )
        score = pool._calculate_score(health)
        assert score < 0.2

    def test_high_latency_penalized(self, pool):
        fast = pool.add("http://10.0.0.1:8080")
        slow = pool.add("http://10.0.0.2:8080")
        for _ in range(5):
            pool.report_success(fast.id, "a.com", 100)
            pool.report_success(slow.id, "a.com", 4500)
        h_fast = pool.db.fetchone(
            "SELECT * FROM proxy_health WHERE proxy_id = ? AND domain = ?", (fast.id, "a.com")
        )
        h_slow = pool.db.fetchone(
            "SELECT * FROM proxy_health WHERE proxy_id = ? AND domain = ?", (slow.id, "a.com")
        )
        assert pool._calculate_score(h_fast) > pool._calculate_score(h_slow)


class TestQuarantine:
    def test_auto_quarantine(self, pool):
        entry = pool.add("http://10.0.0.1:8080")
        for _ in range(15):
            pool.report_failure(entry.id, "test.com", "blocked")
        health = pool.db.fetchone(
            "SELECT quarantined FROM proxy_health WHERE proxy_id = ? AND domain = ?",
            (entry.id, "test.com"),
        )
        assert health["quarantined"] == 1

    def test_quarantine_expiry(self, pool):
        entry = pool.add("http://10.0.0.1:8080")
        for _ in range(15):
            pool.report_failure(entry.id, "test.com", "blocked")

        # manually set quarantine_until to the past
        past = (datetime.now() - timedelta(minutes=5)).isoformat()
        pool.db.execute(
            "UPDATE proxy_health SET quarantined_until = ? WHERE proxy_id = ? AND domain = ?",
            (past, entry.id, "test.com"),
        )
        pool.db.commit()

        pool._check_quarantine_expiry("test.com")
        health = pool.db.fetchone(
            "SELECT quarantined FROM proxy_health WHERE proxy_id = ? AND domain = ?",
            (entry.id, "test.com"),
        )
        assert health["quarantined"] == 0

    def test_quarantine_not_expired(self, pool):
        entry = pool.add("http://10.0.0.1:8080")
        for _ in range(15):
            pool.report_failure(entry.id, "test.com", "blocked")

        selected = pool.select("test.com")
        assert selected is None


class TestWeightedSelection:
    def test_higher_score_selected_more(self, pool):
        p1 = pool.add("http://10.0.0.1:8080")
        p2 = pool.add("http://10.0.0.2:8080")
        p3 = pool.add("http://10.0.0.3:8080")

        # p1 gets great health
        for _ in range(20):
            pool.report_success(p1.id, "sel.com", 100)
        # p2 gets mixed
        for _ in range(5):
            pool.report_success(p2.id, "sel.com", 300)
        for _ in range(5):
            pool.report_failure(p2.id, "sel.com", "slow")
        # p3 gets poor
        for _ in range(2):
            pool.report_success(p3.id, "sel.com", 500)
        for _ in range(5):
            pool.report_failure(p3.id, "sel.com", "error")

        counts: Counter[int] = Counter()
        for _ in range(1000):
            picked = pool.select("sel.com")
            assert picked is not None
            counts[picked.id] += 1

        assert counts[p1.id] > counts[p2.id]
        assert counts[p2.id] > counts[p3.id]


class TestDomainIsolation:
    def test_quarantine_per_domain(self, pool):
        entry = pool.add("http://10.0.0.1:8080")
        pool.report_success(entry.id, "good.com", 100)
        for _ in range(15):
            pool.report_failure(entry.id, "bad.com", "blocked")

        bad_health = pool.db.fetchone(
            "SELECT quarantined FROM proxy_health WHERE proxy_id = ? AND domain = ?",
            (entry.id, "bad.com"),
        )
        assert bad_health["quarantined"] == 1

        picked = pool.select("good.com")
        assert picked is not None
        assert picked.id == entry.id


class TestEmptyPool:
    def test_select_empty(self, pool):
        result = pool.select("test.com")
        assert result is None

    def test_select_all_inactive(self, pool):
        entry = pool.add("http://10.0.0.1:8080")
        pool.remove(entry.id)
        result = pool.select("test.com")
        assert result is None
