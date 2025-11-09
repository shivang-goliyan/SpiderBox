# Technical Requirements Document (TRD)

## 1. Overview
**Project:** spiderbox
**Date:** March 12, 2026
**Based on PRD Version:** 1.0

### 1.1 Technical Summary
spiderbox is a CLI-only Python package. No web server, no API endpoints. The architecture is a pipeline: detect → configure → scrape → extract → output. The three hard engineering problems (anti-detection, stealth profiles, proxy health scoring) each get their own isolated module with clean interfaces. SQLite handles all persistence. Scrapy provides the crawl engine; Playwright provides browser automation for JS-rendered pages.

---

## 2. System Architecture

### 2.1 Architecture Pattern
Modular monolith — single Python package, but internally organized as independent modules that communicate through well-defined interfaces (dataclasses, not raw dicts). No microservices, no IPC, no network calls between components.

### 2.2 High-Level Architecture
```
CLI (Click + Rich)
  │
  ├── crawl command ──→ CrawlOrchestrator
  │                        ├── DetectionEngine.probe(url)
  │                        │     └── returns DetectionResult
  │                        ├── StealthManager.get_profile(detection_result, stealth_level)
  │                        │     └── returns BrowserProfile / RequestConfig
  │                        ├── ProxyPool.select(domain)
  │                        │     └── returns Proxy | None
  │                        ├── Scrapy Spider / Playwright Browser
  │                        │     └── fetches pages
  │                        ├── Extractor.extract(html, schema?)
  │                        │     └── returns structured data
  │                        └── OutputWriter.write(data, format)
  │                              └── JSON / CSV / SQLite
  │
  ├── detect command ──→ DetectionEngine.probe(url)
  │
  └── proxy command ──→ ProxyPool CRUD + health reports
```

### 2.3 Component Breakdown
| Component | Responsibility | Technology | Notes |
|-----------|---------------|-----------|-------|
| CLI | User interface, arg parsing, output formatting | Click + Rich | Entry point. No business logic here. |
| CrawlOrchestrator | Coordinates the full crawl pipeline | Pure Python | Glue code. Calls other modules in sequence. |
| DetectionEngine | Probes sites, identifies bot protection | httpx + regex + heuristics | Most impressive standalone module. |
| StealthManager | Generates browser/request configs per detection result | Playwright stealth patches | Configures Playwright launch options. |
| ProxyPool | Manages proxy lifecycle and health scoring | Pure Python + SQLite | Stateful — persists health data. |
| Extractor | Parses HTML into structured data | BeautifulSoup4 + lxml | Auto-detect tables/lists + custom schemas. |
| OutputWriter | Formats and writes results | json/csv stdlib + sqlite3 | Simple formatters. |
| Storage | SQLite operations, migrations | sqlite3 (stdlib) | No ORM. Raw SQL with a thin wrapper. |

---

## 3. Detection Engine (Deep Dive)

### 3.1 Probe Strategy
The engine uses a multi-step probe:

1. **Initial fetch** — Send a basic GET with a generic User-Agent. Don't try to be stealthy yet.
2. **Header analysis** — Check response headers for detection signatures.
3. **Body analysis** — If the response is an HTML challenge page, parse it for JS challenge patterns.
4. **Cookie analysis** — Check Set-Cookie headers for detection-specific cookies.
5. **Classification** — Score each detection system based on matched signatures. Highest confidence wins.

### 3.2 Detection Signatures

| System | Headers | Cookies | Body Patterns | Confidence Boosters |
|--------|---------|---------|---------------|-------------------|
| Cloudflare | `cf-ray`, `cf-cache-status`, `server: cloudflare` | `__cf_bm`, `cf_clearance` | Challenge page with `/cdn-cgi/` paths, Turnstile widget | Multiple signals = higher confidence |
| DataDome | `x-datadome` | `datadome` | Specific JS challenge with `geo.captcha-delivery.com` | Cookie presence alone is high confidence |
| PerimeterX | `x-px-*` headers | `_px`, `_pxhd` | JS with `/api/v2/collector` calls | Sensor data collection scripts |
| Akamai | `x-akamai-*` | `ak_bmsc`, `bm_sz` | `sensor_data` POST in page scripts | Bot Manager script tags |
| None | Standard headers | No detection cookies | Normal HTML page | Default if no signatures match |

### 3.3 Evasion Profile Mapping
```python
EVASION_PROFILES = {
    "cloudflare": EvasionProfile(
        stealth_level="high",
        require_browser=True,
        tls_rotation=True,
        min_delay_ms=1500,
        proxy_type="residential_preferred",
    ),
    "datadome": EvasionProfile(
        stealth_level="high",
        require_browser=True,
        tls_rotation=True,
        min_delay_ms=2000,
        proxy_type="residential_required",
    ),
    "perimeterx": EvasionProfile(
        stealth_level="high",
        require_browser=True,
        canvas_spoofing=True,
        min_delay_ms=1000,
        proxy_type="residential_preferred",
    ),
    "akamai": EvasionProfile(
        stealth_level="medium",
        require_browser=True,
        sensor_data_handling=True,
        min_delay_ms=1000,
        proxy_type="datacenter_ok",
    ),
    "none": EvasionProfile(
        stealth_level="low",
        require_browser=False,
        min_delay_ms=200,
        proxy_type="any",
    ),
}
```

---

## 4. Stealth Browser Profiles (Deep Dive)

### 4.1 Patch Layers
Stealth is applied in layers, each building on the previous:

**Low (basic headers):**
- Rotate User-Agent from a curated pool of recent real browsers
- Set realistic Accept, Accept-Language, Accept-Encoding headers
- No Playwright — uses httpx with these headers

**Medium (stealth browser):**
- Everything in Low, plus:
- Playwright with `--disable-blink-features=AutomationControlled`
- `navigator.webdriver` set to `undefined`
- Realistic `navigator.plugins` array (PDF viewer, etc.)
- `navigator.languages` matches Accept-Language header
- `window.chrome` object present with expected properties

**High (full fingerprint randomization):**
- Everything in Medium, plus:
- Canvas fingerprint noise: hook `toDataURL` and `toBlob` to add gaussian noise to pixel data
- WebGL: override `UNMASKED_VENDOR_WEBGL` and `UNMASKED_RENDERER_WEBGL` from realistic set
- TLS fingerprint rotation via `curl_cffi` or `tls_client`
- Mouse movement: Bezier curves with 3-5 control points, variable velocity
- Typing: per-keystroke delay sampled from N(μ=80ms, σ=20ms)

### 4.2 Browser Profile Database
Maintain a JSON file of real browser profiles scraped from user-agent databases:
```json
{
  "chrome_120_win": {
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) ...",
    "platform": "Win32",
    "vendor": "Google Inc.",
    "plugins": ["PDF Viewer", "Chrome PDF Viewer", "Chromium PDF Viewer"],
    "webgl_vendor": "Google Inc. (NVIDIA)",
    "webgl_renderer": "ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 ...)",
    "tls_profile": "chrome_120"
  }
}
```
Stealth manager picks a random profile and applies all values consistently (no mixing Chrome UA with Firefox plugins).

---

## 5. Proxy Pool (Deep Dive)

### 5.1 Health Scoring Algorithm

Score for proxy P on domain D:
```
base_score = successes / (successes + failures + 1)
latency_penalty = max(0, 1 - (avg_latency_ms / 5000))
recency_bonus = 1.0 if last_used < 10min ago else 0.8 if < 1hr else 0.5
score = base_score * 0.6 + latency_penalty * 0.3 + recency_bonus * 0.1
```

Quarantine threshold: score < 0.2 for a domain → quarantined for that domain for 30 minutes.

Selection: weighted random where weight = score. If no healthy proxies available for a domain, log a warning and proceed without proxy (or fail if proxy is required by evasion profile).

### 5.2 Rotation Triggers
- HTTP 403 → immediate rotate + mark failure
- CAPTCHA detected in response body → immediate rotate + mark failure
- HTTP 429 → immediate rotate + mark failure + backoff
- Connection timeout → mark failure (don't necessarily rotate — could be the site)
- 3 consecutive failures on same proxy+domain → quarantine

### 5.3 Persistence
SQLite tables: `proxies` and `proxy_health`. Health data survives between CLI invocations. On startup, load health data. On shutdown (or periodically), flush updates.

---

## 6. Extraction Pipeline

### 6.1 Auto-Detection
When no custom schema is provided:
1. Find all `<table>` elements → extract as list of dicts (headers from `<th>`, data from `<td>`)
2. Find repeating sibling elements with similar structure (e.g., `div.product-card` repeated 20x) → extract common fields
3. Fall back to raw text extraction if no patterns found

### 6.2 Custom Spiders
```python
from spiderbox import Spider, Field

class ProductSpider(Spider):
    name = "products"
    start_urls = ["https://example.com/products"]

    title = Field(css="h2.product-title::text")
    price = Field(css="span.price::text", processors=[strip_currency])
    image = Field(css="img.product-image::attr(src)")
```

Spider class extends Scrapy's Spider with a cleaner field definition API.

---

## 7. Error Handling & Logging

- **Logging:** Python `logging` module. Structured format: `[timestamp] [level] [module] message`.
- **Verbose mode:** `--verbose` sets log level to DEBUG. Default is INFO.
- **Rich console:** Warnings and errors get colored output. Progress bars for multi-page crawls.
- **Crash resilience:** If a single page fails, log the error and continue. Don't abort the entire crawl. Partial results are still saved.
- **Exit codes:** 0 = success, 1 = partial failure (some pages failed), 2 = total failure (couldn't scrape anything).

---

## 8. Configuration

### 8.1 Config File: `spiderbox.toml`
```toml
[default]
stealth = "medium"
output = "json"
depth = 2
verbose = false

[proxy]
rotate_on_fail = true
quarantine_minutes = 30
min_score = 0.2

[stealth]
mouse_simulation = true
typing_simulation = true
canvas_noise = true

[rate_limit]
requests_per_second = 2
delay_between_pages_ms = 1000
```

### 8.2 Precedence
CLI flags > environment variables > spiderbox.toml > defaults

---

## 9. Environment & Configuration
| Variable | Purpose | Required |
|----------|---------|----------|
| SPIDERBOX_PROXY_FILE | Path to proxy list file | No |
| SPIDERBOX_2CAPTCHA_KEY | 2Captcha API key (V2) | No |
| SPIDERBOX_LOG_LEVEL | Override log level | No |
| SPIDERBOX_DB_PATH | Custom SQLite DB path | No (default: ~/.spiderbox/data.db) |

---

## 10. Security Considerations

- Proxy credentials may contain auth info (user:pass@host:port) — never log full proxy URLs. Mask credentials in logs.
- SQLite DB in user home directory (~/.spiderbox/) with 0600 permissions.
- No telemetry, no phoning home, no analytics. This is a local tool.
- Rate limiting is enabled by default — be a good citizen. `--no-rate-limit` flag for opt-out.

---

## 11. Technical Risks & Mitigations
| Risk | Impact | Mitigation |
|------|--------|-----------|
| Scrapy + Playwright integration is messy | Core crawl pipeline breaks | Phase 1 spike: test integration early. Fallback: custom async crawler with httpx. |
| TLS fingerprinting libraries are immature | High stealth mode doesn't work | Evaluate curl_cffi and tls_client in Phase 2. Can ship without TLS rotation if needed — canvas/WebGL/navigator spoofing is still valuable. |
| Anti-detection signatures change | Detection engine becomes inaccurate | Signatures are in a JSON config, not hardcoded. Easy to update without code changes. |
| Free proxies are unreliable for testing | Can't validate proxy pool behavior | Budget for a small paid proxy trial. Or use a local proxy server (mitmproxy) to simulate failures. |
| Playwright is heavy (~100MB browser download) | Slow install, large package | Document this in README. Offer a `--no-browser` mode for basic (non-JS) scraping. |
