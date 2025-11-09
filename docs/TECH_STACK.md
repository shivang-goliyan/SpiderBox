# Technology Stack Decision Document

## Project: spiderbox
## Date: March 12, 2026

---

## Decision Summary
| Layer | Chosen | Runner-up | Confidence |
|-------|--------|-----------|-----------|
| Language | Python 3.12 | — | High (no alternative) |
| Crawl Engine | Scrapy 2.11 | Custom httpx async | Medium |
| Browser Automation | Playwright | Selenium | High |
| TLS Fingerprinting | curl_cffi | tls_client | Medium |
| HTML Parsing | BeautifulSoup4 + lxml | parsel (Scrapy built-in) | High |
| CLI Framework | Click + Rich | Typer + Rich | High |
| Local Storage | SQLite (stdlib) | TinyDB | High |
| Job Queue (V2) | Redis | — | High (deferred) |
| Packaging | hatchling | setuptools | High |
| Testing | pytest + pytest-asyncio | unittest | High |
| Linting | ruff | flake8 + black + isort | High |
| Type Checking | mypy (strict) | pyright | High |
| CI | GitHub Actions | — | High |

---

## Detailed Analysis

### Crawl Engine

**Chosen: Scrapy 2.11**

| Option | Pros | Cons | Fit |
|--------|------|------|-----|
| Scrapy | Mature, handles scheduling/dedup/retries, middleware system for stealth injection, well-known in scraping community | Heavy opinions on project structure, integrating Playwright requires scrapy-playwright, stealth patches fight with Scrapy's request pipeline | ⭐ Best fit |
| Custom httpx async | Full control over request lifecycle, easier stealth integration, lighter weight | Reinventing crawl infrastructure (dedup, depth control, link following, rate limiting) | Good |
| Crawlee (Python) | Modern, built-in Playwright support | Younger ecosystem, less portfolio recognition, JS-first project | Weak |

**Decision rationale:** Scrapy is the industry standard in Python scraping. Portfolio reviewers know it. The middleware system lets us inject stealth at the request level without rewriting the crawl loop. The scrapy-playwright integration exists and is maintained.

**Trade-offs accepted:** Scrapy's opinions on project structure add some friction. The Playwright integration requires the `scrapy-playwright` package which adds a dependency. If this integration proves too restrictive for stealth patches, we fall back to a custom httpx crawler — decision point is end of Phase 2.

---

### Browser Automation

**Chosen: Playwright**

| Option | Pros | Cons | Fit |
|--------|------|------|-----|
| Playwright | Async-native, better stealth out of the box, faster than Selenium, better CDP access for fingerprint manipulation | Large binary download (~100MB), Python bindings less mature than Node.js | ⭐ Best fit |
| Selenium | Most widely used, huge community | Slow, easily detected, webdriver flag is hard to hide properly, synchronous | Weak |
| Puppeteer (via pyppeteer) | Good stealth ecosystem (puppeteer-extra-stealth) | Python bindings are a wrapper around Node.js, adds Node dependency | Weak |

**Decision rationale:** Playwright gives us direct CDP (Chrome DevTools Protocol) access for fingerprint manipulation. Async-native means it plays well with Scrapy's Twisted reactor (via scrapy-playwright). The stealth patches we need to write are all CDP-level, which Playwright exposes cleanly.

**Trade-offs accepted:** 100MB browser download on first install. Users need to run `playwright install chromium` after pip install. We'll document this prominently.

---

### TLS Fingerprinting

**Chosen: curl_cffi**

| Option | Pros | Cons | Fit |
|--------|------|------|-----|
| curl_cffi | Impersonates real browser TLS fingerprints (JA3), actively maintained, supports Chrome/Firefox/Safari profiles | C dependency (libcurl), adds binary compilation step | ⭐ Best fit |
| tls_client | Pure Go compiled to shared library, good JA3 support | Less active maintenance, Python bindings via ctypes are fragile | Good |
| Standard httpx/requests | No extra dependencies | Cannot modify TLS fingerprint at all — trivially detectable by JA3 | Not viable for high stealth |

**Decision rationale:** JA3 fingerprinting is how sophisticated bot detectors identify automated tools regardless of other stealth measures. curl_cffi is the most reliable way to impersonate real browser TLS fingerprints from Python. It's actively maintained and supports the browser profiles we need.

**Trade-offs accepted:** Adds a binary dependency. Some users on unusual platforms may have build issues. We'll provide a Docker image as fallback.

---

### CLI Framework

**Chosen: Click + Rich**

| Option | Pros | Cons | Fit |
|--------|------|------|-----|
| Click + Rich | Click is the de facto standard for Python CLIs, Rich gives beautiful terminal output, both well-maintained | Two dependencies instead of one | ⭐ Best fit |
| Typer + Rich | Type-hint-based CLI definition, less boilerplate | Built on Click anyway, magic behavior can be confusing, less control | Good |
| argparse + Rich | No Click dependency | argparse is verbose and ugly for complex CLIs | Weak |

**Decision rationale:** Click handles the CLI argument parsing cleanly. Rich handles progress bars, colored output, and table formatting. Together they make the CLI look professional with minimal code. Typer adds an abstraction layer over Click that we don't need.

---

### Local Storage

**Chosen: SQLite (stdlib sqlite3)**

| Option | Pros | Cons | Fit |
|--------|------|------|-----|
| SQLite via stdlib | Zero dependencies, file-based, fast for our scale, SQL for complex queries on health data | No ORM, manual schema management | ⭐ Best fit |
| TinyDB | Even simpler, JSON-based | No SQL, harder to query health scoring data efficiently | Weak |
| SQLAlchemy + SQLite | ORM convenience | Massive dependency for a simple CLI tool, overkill | Weak |

**Decision rationale:** We store proxy health data, scrape results, and detection caches. All of these benefit from SQL queries (aggregations for health scores, filtering for scrape history). stdlib sqlite3 means zero extra dependencies. We write a thin wrapper (~100 lines) for common operations.

---

## Compatibility Matrix
| Pairing | Compatibility | Notes |
|---------|--------------|-------|
| Scrapy + Playwright | ⚠️ Needs config | Via `scrapy-playwright` package. Requires Twisted-compatible async setup. |
| Scrapy + curl_cffi | ⚠️ Needs custom middleware | curl_cffi replaces Scrapy's default downloader for non-browser requests. Custom download handler needed. |
| Click + Rich | ✅ Excellent | Rich integrates with Click via `rich-click` or manual integration. |
| Playwright + stealth patches | ✅ Excellent | CDP protocol gives full control. |
| mypy + all deps | ✅ Excellent | All chosen libraries have type stubs or inline types. |
| GitHub Actions + Playwright | ⚠️ Needs config | Playwright browsers need to be installed in CI. Caching helps. |

---

## Cost Estimate (Monthly)
| Service | Free Tier | Paid Tier (when needed) |
|---------|-----------|----------------------|
| GitHub | Unlimited public repos, 2000 CI minutes/mo | — |
| 2Captcha (V2) | — | ~$3/1000 CAPTCHAs |
| Proxy provider (testing) | — | ~$5-10 for trial |
| PyPI | Free | — |
| **Total (V1)** | **$0/mo** | **~$10 one-time for testing** |

---

## Dependency List (V1)

### Core
```
scrapy>=2.11,<3.0
scrapy-playwright>=0.0.40
playwright>=1.40
curl-cffi>=0.7
beautifulsoup4>=4.12
lxml>=5.0
click>=8.1
rich>=13.0
```

### Dev
```
pytest>=8.0
pytest-asyncio>=0.23
mypy>=1.8
ruff>=0.4
```

### Exact versions pinned in `pyproject.toml` with compatible release specifiers (`~=`).
