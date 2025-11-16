from spiderbox.db.store import SpiderboxDB


def test_tables_created(tmp_db: SpiderboxDB):
    tables = tmp_db.fetchall(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
    )
    names = [r["name"] for r in tables]
    assert "proxies" in names
    assert "proxy_health" in names
    assert "scrape_results" in names
    assert "detection_cache" in names


def test_insert_proxy(tmp_db: SpiderboxDB):
    tmp_db.execute(
        "INSERT INTO proxies (url, protocol, host, port) VALUES (?, ?, ?, ?)",
        ("http://10.0.0.1:8080", "http", "10.0.0.1", 8080),
    )
    tmp_db.commit()
    row = tmp_db.fetchone("SELECT * FROM proxies WHERE host = ?", ("10.0.0.1",))
    assert row is not None
    assert row["port"] == 8080


def test_context_manager(tmp_path):
    db_path = tmp_path / "ctx.db"
    with SpiderboxDB(db_path=db_path) as db:
        db.execute(
            "INSERT INTO proxies (url, protocol, host, port) VALUES (?, ?, ?, ?)",
            ("socks5://127.0.0.1:1080", "socks5", "127.0.0.1", 1080),
        )
        db.commit()
        assert db.fetchone("SELECT COUNT(*) as c FROM proxies")["c"] == 1
