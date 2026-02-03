import logging
import sqlite3
from pathlib import Path
from typing import Any, Self

log = logging.getLogger(__name__)

_DEFAULT_DB_DIR = Path.home() / ".spiderbox"
_DEFAULT_DB_PATH = _DEFAULT_DB_DIR / "data.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS proxies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL UNIQUE,
    protocol TEXT NOT NULL CHECK(protocol IN ('http', 'socks5')),
    host TEXT NOT NULL,
    port INTEGER NOT NULL,
    requires_auth INTEGER NOT NULL DEFAULT 0,
    active INTEGER NOT NULL DEFAULT 1,
    added_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_proxy_active ON proxies(active);

CREATE TABLE IF NOT EXISTS proxy_health (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proxy_id INTEGER NOT NULL REFERENCES proxies(id) ON DELETE CASCADE,
    domain TEXT NOT NULL,
    successes INTEGER NOT NULL DEFAULT 0,
    failures INTEGER NOT NULL DEFAULT 0,
    total_latency_ms INTEGER NOT NULL DEFAULT 0,
    last_used_at TEXT,
    quarantined INTEGER NOT NULL DEFAULT 0,
    quarantined_until TEXT,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now')),
    UNIQUE(proxy_id, domain)
);

CREATE INDEX IF NOT EXISTS idx_health_proxy_domain ON proxy_health(proxy_id, domain);
CREATE INDEX IF NOT EXISTS idx_health_quarantine ON proxy_health(quarantined, domain);

CREATE TABLE IF NOT EXISTS scrape_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    domain TEXT NOT NULL,
    status_code INTEGER,
    detection_system TEXT,
    proxy_id INTEGER REFERENCES proxies(id) ON DELETE SET NULL,
    stealth_level TEXT,
    duration_ms INTEGER,
    page_count INTEGER DEFAULT 1,
    extracted_data TEXT,
    html_hash TEXT,
    error TEXT,
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_scrape_domain ON scrape_results(domain);
CREATE INDEX IF NOT EXISTS idx_scrape_created ON scrape_results(created_at);

CREATE TABLE IF NOT EXISTS detection_cache (
    domain TEXT PRIMARY KEY,
    system TEXT NOT NULL,
    confidence REAL NOT NULL,
    version TEXT,
    raw_signals TEXT,
    checked_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);
"""


class SpiderboxDB:
    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or _DEFAULT_DB_PATH
        self._conn: sqlite3.Connection | None = None
        self._ensure_dir()

    def _ensure_dir(self) -> None:
        db_dir = self.db_path.parent
        if not db_dir.exists():
            db_dir.mkdir(parents=True)
            db_dir.chmod(0o700)
            log.debug("created db directory %s", db_dir)

    def connect(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path))
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA journal_mode=WAL")
            self._conn.execute("PRAGMA foreign_keys=ON")
        return self._conn

    def init_tables(self) -> None:
        conn = self.connect()
        conn.executescript(_SCHEMA)
        conn.commit()
        log.debug("initialized database tables")

    def execute(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Cursor:
        return self.connect().execute(sql, params)

    def fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> sqlite3.Row | None:
        result: Any = self.execute(sql, params).fetchone()
        return result  # type: ignore[no-any-return]

    def fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[sqlite3.Row]:
        result: Any = self.execute(sql, params).fetchall()
        return result  # type: ignore[no-any-return]

    def commit(self) -> None:
        if self._conn:
            self._conn.commit()

    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None

    def __enter__(self) -> Self:
        self.connect()
        self.init_tables()
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
