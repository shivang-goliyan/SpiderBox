# Database Schema

## Project: spiderbox
## Database: SQLite 3
## ORM: None — thin wrapper over stdlib sqlite3
## Date: March 12, 2026

---

## Entity Relationship Overview
```
[ProxyEntry] 1──→ N [ProxyHealth]  (one health record per domain)
[ScrapeResult] N──→ 1 [ProxyEntry]  (which proxy was used)
[DetectionCache] (standalone, keyed by domain)
```

---

## Tables

### scrape_results
**Purpose:** Stores every scrape outcome with metadata for history and debugging.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | INTEGER | PK, AUTOINCREMENT | |
| url | TEXT | NOT NULL | Target URL |
| domain | TEXT | NOT NULL | Extracted from URL for grouping |
| status_code | INTEGER | | HTTP status received |
| detection_system | TEXT | | What bot protection was detected |
| proxy_id | INTEGER | FK → proxies.id, NULLABLE | NULL if no proxy used |
| stealth_level | TEXT | | low / medium / high |
| duration_ms | INTEGER | | Total time for this scrape |
| page_count | INTEGER | DEFAULT 1 | Pages crawled in this session |
| extracted_data | TEXT | | JSON string of extracted structured data |
| html_hash | TEXT | | SHA256 of raw HTML (for change detection in V2) |
| error | TEXT | NULLABLE | Error message if failed |
| created_at | TEXT | NOT NULL, DEFAULT CURRENT_TIMESTAMP | ISO 8601 |

**Indexes:**
- `idx_scrape_domain` on (domain) — filter scrapes by domain
- `idx_scrape_created` on (created_at) — recent scrapes first

---

### proxies
**Purpose:** Registry of all proxies in the pool.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | INTEGER | PK, AUTOINCREMENT | |
| url | TEXT | NOT NULL, UNIQUE | Full proxy URL (masked in logs) |
| protocol | TEXT | NOT NULL | http / socks5 |
| host | TEXT | NOT NULL | Extracted for display |
| port | INTEGER | NOT NULL | |
| requires_auth | INTEGER | DEFAULT 0 | Boolean: 1 if user:pass present |
| active | INTEGER | DEFAULT 1 | Boolean: 0 = manually disabled |
| added_at | TEXT | NOT NULL, DEFAULT CURRENT_TIMESTAMP | |

**Indexes:**
- `idx_proxy_active` on (active) — only query active proxies

---

### proxy_health
**Purpose:** Per-domain health scores for each proxy. This is the core data structure for the scoring algorithm.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| id | INTEGER | PK, AUTOINCREMENT | |
| proxy_id | INTEGER | FK → proxies.id, NOT NULL | |
| domain | TEXT | NOT NULL | Domain this score applies to |
| successes | INTEGER | DEFAULT 0 | Successful requests count |
| failures | INTEGER | DEFAULT 0 | Failed requests count |
| total_latency_ms | INTEGER | DEFAULT 0 | Sum of all latencies (divide by successes for avg) |
| last_used_at | TEXT | NULLABLE | ISO 8601 timestamp |
| quarantined | INTEGER | DEFAULT 0 | Boolean: 1 = temporarily banned for this domain |
| quarantined_until | TEXT | NULLABLE | ISO 8601 — when quarantine expires |
| updated_at | TEXT | NOT NULL, DEFAULT CURRENT_TIMESTAMP | |

**Indexes:**
- `idx_health_proxy_domain` on (proxy_id, domain) UNIQUE — one record per proxy per domain
- `idx_health_quarantine` on (quarantined, domain) — fast lookup of available proxies

**Computed (in application):**
```
avg_latency_ms = total_latency_ms / max(successes, 1)
base_score = successes / (successes + failures + 1)
```

---

### detection_cache
**Purpose:** Cache detection results to avoid re-probing the same domain on every crawl. TTL-based expiry.

| Field | Type | Constraints | Notes |
|-------|------|-------------|-------|
| domain | TEXT | PK | One entry per domain |
| system | TEXT | NOT NULL | cloudflare / datadome / perimeterx / akamai / none |
| confidence | REAL | NOT NULL | 0.0 to 1.0 |
| version | TEXT | NULLABLE | Detected version if identifiable |
| raw_signals | TEXT | NULLABLE | JSON of matched signatures for debugging |
| checked_at | TEXT | NOT NULL | ISO 8601 |
| expires_at | TEXT | NOT NULL | checked_at + TTL (default 24 hours) |

**Indexes:**
- PK on domain is sufficient — lookups are always by domain

---

## SQL Schema (Ready to Copy)

```sql
-- spiderbox schema v1
-- Run this to initialize the database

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
```

---

## Migration Strategy

No migration framework for V1. Schema changes are handled by:
1. Version number in a `schema_version` pragma or metadata table
2. On startup, check version. If outdated, run ALTER TABLE / CREATE TABLE statements
3. For breaking changes, back up the DB file and recreate

This is a CLI tool with local data. Users can always delete `~/.spiderbox/data.db` and start fresh. No production migration concerns.

---

## Storage Location

Default: `~/.spiderbox/data.db`

Override via `SPIDERBOX_DB_PATH` env var or `--db` CLI flag.

Directory created on first run with `0700` permissions. DB file created with `0600` permissions.
