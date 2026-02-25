# spiderbox

> Scrape sites that don't want to be scraped.

![version](https://img.shields.io/badge/version-0.1.0-blue)
![python](https://img.shields.io/badge/python-3.12%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![status](https://img.shields.io/badge/status-alpha-yellow)

spiderbox is a CLI scraping toolkit that fingerprints bot detection systems — Cloudflare, DataDome, PerimeterX, Akamai — and automatically configures the right evasion strategy. It handles TLS fingerprint rotation, browser stealth patches, proxy health scoring, and human-like input simulation so you can focus on what to scrape instead of how to not get blocked.

## Install

```bash
pip install spiderbox
playwright install chromium
```

From source:

```bash
git clone https://github.com/ShivangGoliyan/spiderbox.git
cd spiderbox
pip install -e ".[dev]"
playwright install chromium
```

Or from a built wheel:

```bash
python -m build
pip install dist/spiderbox-0.1.0-py3-none-any.whl
```

Needs Python 3.12+. Playwright is optional if you only use `--no-browser` mode.

### Docker

```bash
docker build -t spiderbox .
docker run --rm spiderbox --version
docker run --rm spiderbox detect https://target.com
docker run --rm -v $(pwd)/output:/output spiderbox crawl https://target.com -o json --output-dir /output
```

Or with docker compose:

```bash
docker compose run --rm spiderbox detect https://target.com
docker compose run --rm spiderbox crawl https://target.com -o csv --output-dir /output
```

The compose setup mounts a persistent volume for the SQLite database at `~/.spiderbox/` inside the container, so detection cache and proxy health data survive between runs.

## Quick Start

```bash
# probe what's protecting a site
spiderbox detect https://target.com

# scrape with auto-detection and stealth
spiderbox crawl https://target.com -d 2 -o json

# HTTP-only mode (no browser overhead)
spiderbox crawl https://target.com --no-browser --stealth low

# output as CSV
spiderbox crawl https://target.com -o csv --output-dir ./data
```

## What It Does

```
              ┌─────────┐
  URL ──────▸ │ DETECT  │  probe headers, cookies, body for
              │         │  Cloudflare / DataDome / PX / Akamai
              └────┬────┘
                   │
                   ▼
              ┌─────────┐
              │CONFIGURE│  pick stealth level, TLS profile,
              │         │  proxy, delays based on detection
              └────┬────┘
                   │
          ┌────────┴────────┐
          ▼                 ▼
   ┌────────────┐    ┌───────────┐
   │ PLAYWRIGHT │    │ curl_cffi │  browser or HTTP,
   │  (stealth) │    │   (TLS)   │  depending on target
   └─────┬──────┘    └─────┬─────┘
         └────────┬────────┘
                  ▼
           ┌───────────┐
           │  EXTRACT   │  tables, repeating patterns,
           │            │  or schema-defined fields
           └─────┬─────┘
                 ▼
           ┌───────────┐
           │  OUTPUT    │  JSON / CSV / SQLite
           └───────────┘
```

## Features

**Detection Engine** — probes a target URL and identifies which bot protection system is active. Each system has weighted signal checks (headers, cookies, body patterns) that produce a confidence score. Results are cached per-domain in SQLite so repeat crawls skip the probe.

**Stealth Browser Profiles** — Playwright with patches that defeat common fingerprinting: canvas noise injection, WebGL vendor/renderer spoofing, `navigator.webdriver` removal, chrome.runtime stubs. Mouse movements follow bezier curves, keystrokes use gaussian-distributed delays.

**TLS Fingerprint Rotation** — HTTP requests go through curl_cffi which impersonates real browser TLS handshakes (JA3/JA4 fingerprints). Prevents the "claims to be Chrome but TLS says curl" detection that DataDome uses.

**Proxy Pool with Health Scoring** — per-domain health tracking with weighted scoring (success rate × 0.6 + latency × 0.3 + recency × 0.1). Bad proxies get quarantined per-domain, not globally. Weighted random selection keeps scoring data fresh.

**Structured Extraction** — auto-extracts HTML tables and repeating element groups. Also supports schema-based extraction via `Spider` subclasses with CSS/XPath selectors and processor pipelines.

**Scrapy Integration** — generic spider with stealth middleware for projects that need Scrapy's crawling infrastructure.

## CLI Reference

### `spiderbox detect <url>`

Probe a URL and report which bot detection system is active.

```
Options:
  --skip-cache    Bypass cached detection results
  --json          Output raw JSON instead of a table
```

### `spiderbox crawl <url>`

Run a full scrape: detect → configure stealth → fetch pages → extract → write output.

```
Options:
  -d, --depth N             Link-follow depth, 0 = single page (default: 1)
  -o, --output FORMAT       json, csv, or sqlite (default: json)
  --output-dir PATH         Where to write files (default: ./output)
  -s, --stealth LEVEL       low, medium, or high (default: medium)
  --no-browser              HTTP only, skip Playwright
  --no-rate-limit           Disable request delays
  --skip-detection          Skip the anti-detection probe
  --proxy URL               Use a specific proxy
  --user-agent STRING       Override User-Agent
```

Exit codes: `0` success, `1` partial failure (some pages failed), `2` total failure.

### `spiderbox proxy <subcommand>`

Manage the proxy pool.

```bash
spiderbox proxy add socks5://192.168.1.100:1080
spiderbox proxy add http://user:pass@10.0.0.2:3128
spiderbox proxy list
spiderbox proxy health --domain target.com
spiderbox proxy remove 3
```

### Global Options

```
  -v, --verbose     Debug logging
  -q, --quiet       Errors only
  --db PATH         Custom SQLite database path
  --version         Show version
```

## Configuration

spiderbox looks for `spiderbox.toml` in the current directory, then `~/.spiderbox/spiderbox.toml`. Values merge in this order (last wins):

```
defaults → config file → env vars → CLI flags
```

Example config (all values shown are defaults):

```toml
[default]
stealth = "medium"         # low, medium, high
output = "json"            # json, csv, sqlite
output_dir = "./output"
depth = 1                  # 0 = single page

[proxy]
rotate_on_fail = true
quarantine_minutes = 30
min_score = 0.2

[stealth]
mouse_simulation = true
typing_simulation = true
canvas_noise = true
webgl_spoofing = true

[rate_limit]
requests_per_second = 2
delay_between_pages_ms = 1000

[detection]
cache_ttl_hours = 24
min_confidence = 0.3
```

Environment variables: `SPIDERBOX_STEALTH`, `SPIDERBOX_OUTPUT`, `SPIDERBOX_DEPTH`, `SPIDERBOX_DB_PATH`, `SPIDERBOX_LOG_LEVEL`.

## Project Structure

```
spiderbox/
├── cli/            Click commands (crawl, detect, proxy)
├── core/           Orchestrator, config, models, exceptions
├── detect/         Bot detection engine + signal signatures
├── stealth/        Browser patches, mouse/keyboard simulation, TLS
├── proxy/          Pool management, health scoring, rotation
├── extract/        Table/pattern extraction, schema spider
├── output/         JSON, CSV, SQLite writers
└── db/             SQLite storage layer
```

## Known Issues / Roadmap

- Detection probe is HTTP-only — some systems only reveal themselves after JS execution. Headless browser probing is planned.
- No compound detection yet — sites stacking multiple systems (e.g. Cloudflare CDN + DataDome app layer) report only the highest-confidence match.
- Sensor data handling for Akamai/PX is stubbed. Generating valid sensor payloads is non-trivial.
- Redis-backed job queue and scheduled scrapes planned for v2.
- Browser fingerprint profiles use placeholder data — real-world profile collection is on the list.
- Definition list (`<dl>`) extraction not implemented yet.

## Development

```bash
# run tests
pytest -v

# type checking
mypy spiderbox --strict

# lint + format
ruff check spiderbox tests
ruff format spiderbox tests
```

## Contributing

Fork it, branch off `main`, open a PR. Keep commits atomic and use conventional prefixes (`feat:`, `fix:`, `test:`, etc.). Run the full test suite before pushing — `pytest && mypy spiderbox --strict && ruff check`.

## License

MIT
