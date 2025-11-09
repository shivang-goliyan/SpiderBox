# CLI Specification

## Project: spiderbox
## Entry Point: `spiderbox` (via pyproject.toml scripts)
## Date: March 12, 2026

---

## Global Options
| Flag | Type | Default | Description |
|------|------|---------|-------------|
| `--version` | flag | — | Print version and exit |
| `--verbose` / `-v` | flag | false | Set log level to DEBUG |
| `--quiet` / `-q` | flag | false | Suppress all output except errors |
| `--db PATH` | string | ~/.spiderbox/data.db | Custom SQLite database path |
| `--config PATH` | string | ./spiderbox.toml | Custom config file path |

---

## Commands

### `spiderbox crawl <URL>`
**Purpose:** Run a full scrape with auto-detection, stealth, and extraction.

| Argument/Flag | Type | Required | Default | Description |
|---------------|------|----------|---------|-------------|
| `URL` | argument | yes | — | Target URL to scrape |
| `--depth` / `-d` | int | no | 1 | How many levels of links to follow (0 = single page) |
| `--output` / `-o` | choice | no | json | Output format: `json`, `csv`, `sqlite` |
| `--output-dir` | path | no | ./output/ | Directory for output files |
| `--stealth` / `-s` | choice | no | medium | Stealth level: `low`, `medium`, `high` |
| `--no-browser` | flag | no | false | Skip Playwright, use HTTP only (fast but no JS rendering) |
| `--no-rate-limit` | flag | no | false | Disable rate limiting |
| `--skip-detection` | flag | no | false | Skip anti-detection probe, use stealth level as-is |
| `--proxy` | string | no | — | Use a specific proxy URL (overrides pool selection) |
| `--user-agent` | string | no | — | Override User-Agent (overrides profile selection) |

**Output (normal):**
```
Detecting protection on example.com... Cloudflare (confidence: 0.92)
Applying high stealth profile (chrome_120_win)
Using proxy: 192.168.1.***:8080
Crawling... ━━━━━━━━━━━━━━━━━━━━ 100% 12/12 pages [00:34]
Extracted 47 items
Output saved to: ./output/example_com_20260312_143022.json

Summary:
  Pages: 12  |  Items: 47  |  Duration: 34s  |  Errors: 0
```

**Output (verbose):** Adds detection signals, proxy selection reasoning, per-page status, extraction details.

**Exit codes:**
- 0: All pages scraped successfully
- 1: Some pages failed (partial results saved)
- 2: Complete failure (no results)

---

### `spiderbox detect <URL>`
**Purpose:** Probe a URL and identify its bot detection system.

| Argument/Flag | Type | Required | Default | Description |
|---------------|------|----------|---------|-------------|
| `URL` | argument | yes | — | Target URL to probe |
| `--skip-cache` | flag | no | false | Ignore cached results, probe fresh |
| `--json` | flag | no | false | Output as JSON (for scripting) |

**Output (normal):**
```
Probing https://example.com...

Detection Result:
  System:     Cloudflare
  Confidence: 0.92
  Version:    v2 (Turnstile)
  Signals:    cf-ray header, __cf_bm cookie, challenge page

Recommended evasion:
  Stealth:    high
  Browser:    required
  TLS:        rotation enabled
  Proxy:      residential preferred
  Min delay:  1500ms
```

**Output (--json):**
```json
{
  "system": "cloudflare",
  "confidence": 0.92,
  "version": "v2",
  "signals": ["cf-ray header", "__cf_bm cookie", "challenge page"],
  "evasion": {
    "stealth_level": "high",
    "require_browser": true,
    "tls_rotation": true,
    "proxy_type": "residential_preferred",
    "min_delay_ms": 1500
  }
}
```

---

### `spiderbox proxy` (subgroup)

#### `spiderbox proxy add <PROXY_URL>`
**Purpose:** Add a proxy to the pool.

| Argument | Type | Required | Description |
|----------|------|----------|-------------|
| `PROXY_URL` | argument | yes | Full proxy URL: `protocol://[user:pass@]host:port` |

**Output:**
```
Added proxy #3: socks5://192.168.1.100:1080 (no auth)
```

**Errors:**
- Invalid URL format → "Invalid proxy URL. Expected: protocol://[user:pass@]host:port"
- Duplicate → "Proxy already exists (id: 2)"

---

#### `spiderbox proxy list`
**Purpose:** Show all proxies in the pool.

**Output:**
```
┌────┬──────────┬──────────────────┬────────┬──────────┐
│ ID │ Protocol │ Host:Port        │ Auth   │ Status   │
├────┼──────────┼──────────────────┼────────┼──────────┤
│ 1  │ http     │ 45.32.10.5:8080  │ yes    │ active   │
│ 2  │ socks5   │ 192.168.1.100:.. │ no     │ active   │
│ 3  │ http     │ 10.0.0.5:3128    │ no     │ disabled │
└────┴──────────┴──────────────────┴────────┴──────────┘
3 proxies (2 active)
```

---

#### `spiderbox proxy remove <ID>`
**Purpose:** Deactivate a proxy (soft delete).

**Output:**
```
Proxy #3 deactivated.
```

---

#### `spiderbox proxy health [--domain DOMAIN]`
**Purpose:** Show health scores for all proxies, optionally filtered by domain.

**Output:**
```
Proxy Health Report
Domain filter: all

┌────┬──────────────────┬────────────┬───────┬────────┬─────────┬────────────┐
│ ID │ Host:Port        │ Domain     │ Score │ Ok/Fail│ Avg ms  │ Status     │
├────┼──────────────────┼────────────┼───────┼────────┼─────────┼────────────┤
│ 1  │ 45.32.10.5:8080  │ amazon.com │ 0.87  │ 45/3   │ 230     │ healthy    │
│ 1  │ 45.32.10.5:8080  │ ebay.com   │ 0.62  │ 12/5   │ 890     │ healthy    │
│ 2  │ 192.168.1.100:.. │ amazon.com │ 0.15  │ 2/8    │ 3200    │ quarantine │
└────┴──────────────────┴────────────┴───────┴────────┴─────────┴────────────┘
```

---

## Error Handling

All commands follow a consistent error pattern:

**User errors (bad input):**
```
Error: Invalid stealth level 'extreme'. Choose from: low, medium, high
```

**Network errors:**
```
Warning: Could not reach https://example.com (connection timeout)
Retrying in 3s...
Error: Failed after 3 attempts. Check the URL and your network connection.
```

**Missing dependencies:**
```
Error: Playwright browsers not installed.
Run: playwright install chromium
```

**Proxy pool empty (when evasion profile wants a proxy):**
```
Warning: Evasion profile recommends a residential proxy, but no proxies configured.
Proceeding without proxy. Detection risk is higher.
Add proxies with: spiderbox proxy add <url>
```

---

## Configuration Precedence

1. CLI flags (highest)
2. Environment variables (SPIDERBOX_*)
3. spiderbox.toml in current directory
4. spiderbox.toml in ~/.spiderbox/
5. Built-in defaults (lowest)
