# Product Requirements Document (PRD)

## 1. Product Overview
**Project Name:** spiderbox
**Builder:** Shivang
**Date:** March 12, 2026
**Version:** 1.0
**Mode:** Builder

### 1.1 One-Liner
A Python CLI scraping framework that auto-detects and bypasses bot protection systems using adaptive stealth profiles and managed proxy rotation.

### 1.2 Problem Statement
Web scraping is the most common Python automation job on Upwork. Every client has the same story: they hired someone, the scraper worked for a week, then the target site updated its bot detection and everything broke. Existing tools (Scrapy, requests+BS4, Selenium) leave anti-detection entirely to the developer. There's no framework that treats bot evasion as a first-class concern with automatic adaptation.

The real problem isn't scraping — it's staying undetected. That's the hard engineering this project solves.

### 1.3 Target User
Two audiences:
1. **Portfolio reviewer** — hiring managers at DeFi protocols / tech companies evaluating Shivang's systems engineering depth. They care about the detection engine, proxy scoring algorithm, and stealth architecture.
2. **Upwork client** — anyone posting a scraping job. Having this in the portfolio signals "this person knows why scrapers break and built against it."

### 1.4 Success Criteria
- Anti-detection engine correctly identifies Cloudflare, DataDome, PerimeterX, and Akamai on test targets
- Stealth browser profiles pass bot detection checks (e.g., bot.sannysoft.com, browserleaks.com)
- Proxy pool health scoring demonstrably routes traffic to better-performing proxies over time
- Clean `pip install spiderbox` works and CLI is functional
- docs/ANTI_DETECTION.md and docs/PROXY_MANAGEMENT.md are impressive standalone reads
- GitHub repo looks like a real tool, not a homework assignment

---

## 2. Feature Breakdown

### 2.1 🚀 V1 — MUST SHIP

- **Anti-detection engine** — Probes target sites, identifies bot protection system (Cloudflare, DataDome, PerimeterX, Akamai, or none), auto-selects evasion strategy. This is THE showcase feature.
- **Stealth browser profiles** — Playwright with custom patches: navigator overrides, canvas/WebGL fingerprint noise, TLS rotation, human-like mouse/keyboard simulation. Configurable stealth levels (low/medium/high).
- **Proxy pool with health scoring** — Manages HTTP/SOCKS5 proxies. Per-domain success/fail/latency tracking. Weighted random selection. Auto-quarantine bad proxies. Auto-rotate on detection.
- **CLI interface** — Click-based. Core commands: `crawl`, `detect`, `proxy` management. Rich terminal output.
- **Structured data extraction** — Auto-detect tables, lists, product grids from HTML. Not just raw dumps.
- **Output formats** — JSON and CSV for V1. SQLite for local result storage.
- **SQLite storage layer** — Stores scrape results, proxy health data, scrape history. No external DB dependency for V1.

### 2.2 📦 V2 — NEXT RELEASE

- **Cron-based scheduling** — `spiderbox schedule <url> --cron "0 */6 * * *"`. Requires Redis for job queue.
- **Change detection** — `spiderbox diff <url>` compares current vs previous scrape, alerts on changes.
- **Webhook output** — POST results to a URL after scrape completes.
- **CAPTCHA solving integration** — 2Captcha/Anti-Captcha API. Detect CAPTCHA, route to solver, inject solution. Moves to V2 because it requires paid API keys and adds complexity.

### 2.3 🔮 V3+ — VISION

- **Distributed scraping** — Multiple workers coordinating via Redis. Horizontal scaling.
- **Browser recording → spider generation** — Record a browsing session, auto-generate a spider from it.
- **Visual scrape builder** — Point-and-click selector tool for non-technical users.
- **SaaS wrapper** — Web UI for managing scrape jobs. Subscription model.

---

## 3. User Roles
| Role | V1? | Description |
|------|-----|-------------|
| Developer (CLI user) | Yes | Runs spiderbox from terminal. Configures spiders, proxies, output. |
| Portfolio reviewer | Yes | Reads code, docs, README. Evaluates architecture decisions. |

---

## 4. Functional Requirements (V1 Only)

### 4.1 Anti-Detection Engine
**Priority:** 🚀 V1 MUST SHIP — This is the hero feature.

**Requirements:**
- FR-1.1: Given a URL, the engine sends a probe request and analyzes the response to identify the bot detection system in use.
- FR-1.2: Detection covers: Cloudflare (cf-ray header, challenge page patterns, __cf_bm cookie), DataDome (datadome cookie, JS challenge format), PerimeterX (_px cookie, JS sensor challenge), Akamai (sensor_data POST requirements), and "none" (no advanced detection).
- FR-1.3: Detection returns a structured result: `{ system: str, confidence: float, version: str | None }`.
- FR-1.4: Based on the detected system, the engine auto-selects an evasion profile that configures stealth level, proxy requirements, and timing parameters.
- FR-1.5: Detection logic is documented in `docs/ANTI_DETECTION.md` with each system's signatures, detection method, and evasion strategy.

**Done When:**
- Running `spiderbox detect <url>` against a Cloudflare-protected site returns `{ system: "cloudflare", confidence: >0.8 }`
- Running against an unprotected site returns `{ system: "none" }`
- docs/ANTI_DETECTION.md exists and explains each detection signature

### 4.2 Stealth Browser Profiles
**Priority:** 🚀 V1 MUST SHIP

**Requirements:**
- FR-2.1: Playwright browser instances launch with stealth patches applied: navigator.webdriver set to false, realistic plugins array, matching languages.
- FR-2.2: Canvas fingerprint randomization — adds slight gaussian noise to canvas rendering to vary the fingerprint per session.
- FR-2.3: WebGL fingerprint — randomizes renderer/vendor strings from a curated set of real browser profiles.
- FR-2.4: TLS fingerprint rotation — cycles through real TLS client hello profiles (Chrome 120, Firefox 121, Safari 17).
- FR-2.5: Mouse movement simulation — moves along Bezier curves with variable speed, not instant teleportation.
- FR-2.6: Typing simulation — variable keystroke delay following gaussian distribution.
- FR-2.7: Three stealth levels: low (basic header spoofing), medium (stealth browser with navigator patches), high (full fingerprint randomization + residential proxy required).

**Done When:**
- A high-stealth profile passes bot.sannysoft.com checks (navigator.webdriver = false, no automation flags)
- Canvas fingerprint differs between consecutive sessions
- Mouse paths are curved, not linear (visually verifiable in trace logs)

### 4.3 Proxy Pool with Health Scoring
**Priority:** 🚀 V1 MUST SHIP

**Requirements:**
- FR-3.1: ProxyPool class accepts proxies (HTTP, SOCKS5) via CLI or config file.
- FR-3.2: Each proxy maintains per-domain health scores: `{ domain: { success: int, fail: int, avg_latency_ms: float, last_used: datetime } }`.
- FR-3.3: Proxy selection uses weighted random by health score — higher score = more likely selected.
- FR-3.4: If a proxy's domain score drops below configurable threshold, it's quarantined for that domain (still usable for others).
- FR-3.5: On 403, CAPTCHA detection, or rate limit response, the current proxy is marked as failed for that domain and rotation happens immediately.
- FR-3.6: Proxy health data persists in SQLite between sessions.
- FR-3.7: Health scoring algorithm is documented in `docs/PROXY_MANAGEMENT.md`.

**Done When:**
- Adding 5 proxies and scraping a domain results in the best-performing proxy getting selected more frequently over time
- A proxy that returns 3 consecutive 403s gets quarantined for that domain
- `spiderbox proxy health` shows per-domain scores

### 4.4 CLI Interface
**Priority:** 🚀 V1 MUST SHIP

**Requirements:**
- FR-4.1: `spiderbox crawl <url> --depth N --output [json|csv|sqlite]` — crawls the target with auto-detection and stealth.
- FR-4.2: `spiderbox detect <url>` — runs detection only, prints result.
- FR-4.3: `spiderbox proxy add <proxy_url>` / `spiderbox proxy list` / `spiderbox proxy remove <id>` / `spiderbox proxy health` — manage proxy pool.
- FR-4.4: Rich terminal output: progress bars during crawl, colored log levels, structured result display.
- FR-4.5: Configuration via `spiderbox.toml` or CLI flags. CLI flags override config file.
- FR-4.6: `--stealth [low|medium|high]` flag on crawl command. Defaults to medium.
- FR-4.7: `--verbose` flag for detailed logging including detection decisions and proxy selections.

**Done When:**
- All commands listed above execute without errors
- `spiderbox crawl` with `--output json` produces valid JSON
- Progress bar shows during multi-page crawls
- `--verbose` shows which detection system was identified and which proxy was selected

### 4.5 Structured Data Extraction
**Priority:** 🚀 V1 MUST SHIP

**Requirements:**
- FR-5.1: Auto-detect HTML tables and extract as structured data (list of dicts).
- FR-5.2: Auto-detect repeating list patterns (e.g., product cards, search results) and extract as structured arrays.
- FR-5.3: User can define custom extraction schemas via a spider class that specifies CSS/XPath selectors and field names.
- FR-5.4: Extraction pipeline: raw HTML → parse → validate → transform → output.

**Done When:**
- Crawling a page with an HTML table produces a JSON array of row objects
- Custom spider with CSS selectors extracts specified fields correctly
- Extraction handles malformed HTML gracefully (no crashes)

### 4.6 Output & Storage
**Priority:** 🚀 V1 MUST SHIP

**Requirements:**
- FR-6.1: JSON output — pretty-printed, valid JSON file.
- FR-6.2: CSV output — proper escaping, headers from field names.
- FR-6.3: SQLite storage — scrape results stored with metadata (url, timestamp, status, duration). Queryable history.
- FR-6.4: All outputs include scrape metadata: URL, timestamp, detection system found, proxy used, duration.

**Done When:**
- `--output json` produces a valid, readable JSON file
- `--output csv` produces a valid CSV openable in any spreadsheet app
- SQLite DB contains a browsable history of all scrapes with metadata

---

## 5. Non-Functional Requirements

- **Performance:** Crawl 100 pages in under 5 minutes on a decent connection (no stealth overhead should make it 10x slower than raw requests).
- **Security:** Proxy credentials stored in config file, not hardcoded. `.env` for sensitive values. No credentials in logs.
- **Scale target:** Single machine. Handles crawl depths up to 5 levels, hundreds of pages per session. Not distributed.
- **Device support:** Linux and macOS. Windows support is nice-to-have, not V1.
- **Python version:** 3.12+.

---

## 6. Technical Specifications
| Component | Technology | Why |
|-----------|-----------|-----|
| Core framework | Scrapy | Battle-tested crawl engine. Don't reinvent the spider lifecycle. |
| Browser automation | Playwright | Better stealth capabilities than Selenium. Async-native. |
| Proxy management | Custom (Python) | No existing library handles per-domain health scoring. |
| CLI | Click + Rich | Click for arg parsing, Rich for pretty terminal output. |
| Local storage | SQLite | Zero-dependency, file-based. Perfect for a CLI tool. |
| Job queue (V2) | Redis | Only needed when scheduling lands. Not V1. |
| Packaging | hatchling (pyproject.toml) | Modern Python packaging. pip installable. |
| Testing | pytest + pytest-asyncio | Standard. Mock network calls, test logic. |
| Linting | ruff | Fast, replaces flake8+isort+black. |
| Type checking | mypy (strict) | Portfolio project — show rigor. |
| CI | GitHub Actions | pytest + mypy + ruff on push. |
| Containerization | Docker | docker-compose for Redis (V2), but V1 runs without Docker. |

---

## 7. Data Model (V1)

### Core Entities:

- **ScrapeResult**: url, html_hash, extracted_data (JSON), detection_system, proxy_used, status_code, duration_ms, created_at
- **ProxyEntry**: id, url, protocol (http/socks5), added_at, active (bool)
- **ProxyHealth**: proxy_id, domain, successes, failures, avg_latency_ms, last_used, quarantined (bool)
- **DetectionCache**: domain, system, confidence, version, checked_at (avoid re-probing same domain repeatedly)

### Entity Relationships:
- ProxyEntry 1→N ProxyHealth (one health record per domain per proxy)
- ScrapeResult references ProxyEntry.id and detection system string

---

## 8. Monetization Strategy
Not applicable for V1. This is a portfolio/open-source project. Potential future paths:
- SaaS wrapper with managed proxies (V3+)
- Premium proxy pool integrations
- Consulting/freelance work driven by the portfolio piece

---

## 9. Open Questions

- 🤔 **Real proxy testing** — Need at least a few working proxies to test the pool. Free proxy lists are unreliable. Budget ~$5-10 for a small residential proxy trial?
- 🤔 **CAPTCHA solving in V1 or V2?** — Currently slotted V2. If it's easy to stub out the interface without the paid API, could include the framework in V1 with a "bring your own API key" approach.
- 🤔 **Scrapy vs custom crawler** — Scrapy brings a lot of built-in machinery but also opinions. If stealth integration gets messy, a custom async crawler with httpx + Playwright might be cleaner. Decision point: Phase 1 spike.
- 🤔 **TLS fingerprinting** — Requires `curl_cffi` or `tls_client` library for actual TLS rotation. Standard `requests`/`httpx` can't change TLS fingerprints. Need to evaluate which library is most maintained.

---

## Revision History
| Version | Date | Changes |
|---------|------|---------|
| 1.0 | March 12, 2026 | Initial PRD |
