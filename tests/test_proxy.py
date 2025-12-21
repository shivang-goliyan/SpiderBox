from datetime import datetime, timedelta
from collections import Counter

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

