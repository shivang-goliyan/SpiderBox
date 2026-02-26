# spiderbox

> Scrape sites that don't want to be scraped.

![version](https://img.shields.io/badge/version-0.1.0-blue)
![python](https://img.shields.io/badge/python-3.12%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![status](https://img.shields.io/badge/status-alpha-yellow)

Most scraping tools break the moment a site has real bot protection. You get 403s, CAPTCHAs, or silent fingerprint bans — and then you're on your own figuring out why.

spiderbox handles the hard part. Point it at a URL, and it figures out what's blocking you (Cloudflare? Akamai? DataDome?), configures the right evasion strategy, and scrapes the page with stealth browser profiles or TLS-rotated HTTP requests. You get structured data out — JSON, CSV, or SQLite.

<p align="center">
  <img src="Screenshots/architecture design spiderbox.png" alt="spiderbox architecture" width="750"/>
</p>

---

## See It Work

Detecting Akamai on nike.com, then crawling the page in one shot:

<p align="center">
  <img src="Screenshots/spiderbox detect and crawl on nike.png" alt="detect and crawl on nike.com" width="800"/>
</p>

That's it. One command to detect, one to crawl. The output tells you exactly what happened — which system was found, what stealth level was used, how long it took, and where the data landed.

---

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

Or build a wheel:

```bash
python -m build
pip install dist/spiderbox-0.1.0-py3-none-any.whl
```

Python 3.12+ required. Playwright is optional if you only use `--no-browser` mode.

### Docker

```bash
docker build -t spiderbox .
docker run --rm spiderbox detect https://target.com
docker run --rm -v $(pwd)/output:/output spiderbox crawl https://target.com -o json --output-dir /output
```

Or with compose:

```bash
docker compose run --rm spiderbox detect https://target.com
docker compose run --rm spiderbox crawl https://target.com -o csv --output-dir /output
```

The compose setup mounts a persistent volume for the SQLite database, so detection cache and proxy health data survive between runs.

---

## How It Works

The pipeline has five stages. Every crawl runs through all of them automatically.

**1. Detect** — HTTP probe against the target. Checks response headers, cookies, and body content against weighted signal signatures for Cloudflare, DataDome, PerimeterX, and Akamai. Each match gets a confidence score. Results are cached per-domain in SQLite so repeat crawls skip the probe.

**2. Configure** — Based on what was detected, spiderbox picks the right evasion profile: stealth level, whether to use a full browser or just TLS-rotated HTTP, minimum delays between requests, and proxy requirements.

**3. Fetch** — Two engines depending on what the target needs:
- **Playwright** with stealth patches — canvas noise injection, WebGL spoofing, `navigator.webdriver` removal, chrome.runtime stubs. Mouse movements follow bezier curves, keystrokes use gaussian delays.
- **curl_cffi** for HTTP-only — impersonates real browser TLS handshakes (JA3/JA4 fingerprints). Stops the "claims to be Chrome but TLS says python-requests" detection.

**4. Extract** — Auto-extracts HTML tables and repeating element groups. Also supports schema-based extraction via `Spider` subclasses with CSS/XPath selectors and processor pipelines.

**5. Output** — Writes structured data as JSON, CSV, or directly into SQLite.

Here's what the scraped JSON looks like after crawling nike.com — full metadata plus extracted page content:

<p align="center">
  <img src="Screenshots/scarping crawl result nike.png" alt="scraped JSON output from nike.com" width="800"/>
</p>

---

## Proxy Management

spiderbox tracks proxy health **per domain**, not globally. A proxy that's slow on one site might be fine on another — so it doesn't penalize across the board.

Health scoring uses a weighted formula: `success_rate × 0.6 + latency × 0.3 + recency × 0.1`. Bad proxies get quarantined for that specific domain. Weighted random selection ensures even lower-scored proxies get occasional traffic to keep their scores fresh.

<p align="center">
  <img src="Screenshots/adding proxy and proxy list.png" alt="proxy pool management" width="800"/>
</p>

```bash
spiderbox proxy add socks5://192.168.1.100:1080
spiderbox proxy add http://us-proxy.rotating.io:8080
spiderbox proxy list
spiderbox proxy health --domain nike.com
spiderbox proxy remove 3
```

---

## CLI Reference

### `spiderbox detect <url>`

Probe a URL for bot detection systems.

```
Options:
  --skip-cache    Bypass cached detection results
  --json          Output raw JSON instead of a table
```

### `spiderbox crawl <url>`

Full pipeline: detect → configure stealth → fetch → extract → output.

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

### Global Options

```
  -v, --verbose     Debug logging
  -q, --quiet       Errors only
  --db PATH         Custom SQLite database path
  --version         Show version
```

---

## Configuration

spiderbox looks for `spiderbox.toml` in the current directory, then `~/.spiderbox/spiderbox.toml`. Values merge in this order (last wins):

```
defaults → config file → env vars → CLI flags
```

```toml
[default]
stealth = "medium"
output = "json"
output_dir = "./output"
depth = 1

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

---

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
pytest -v
mypy spiderbox --strict
ruff check spiderbox tests
ruff format spiderbox tests
```

## Contributing

Fork it, branch off `main`, open a PR. Keep commits atomic and use conventional prefixes (`feat:`, `fix:`, `test:`, etc.). Run the full test suite before pushing — `pytest && mypy spiderbox --strict && ruff check`.

## License

MIT
