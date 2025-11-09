# Build Order — Implementation Plan

## Project: spiderbox
## Date: March 12, 2026
## Estimated Total Time: ~100-120 hours

---

## Philosophy
Each phase produces something runnable and testable from the terminal. No phase should go longer than 2 days without a checkpoint. The three hard problems (detection, stealth, proxy scoring) are built sequentially — each one depends on the previous being at least functional.

---

## Phase 0: Project Scaffolding [~4 hours]
**Goal:** Repo initialized, package structure in place, CLI skeleton works, SQLite DB creates on first run.

- [ ] Init git repo, set git identity
- [ ] Create `pyproject.toml` with hatchling, all dependencies, CLI entry point
- [ ] Create project directory structure (see below)
- [ ] Implement `spiderbox/db/store.py` — thin SQLite wrapper, auto-creates DB + tables on first access
- [ ] Implement CLI skeleton with Click: `spiderbox --version`, `spiderbox --help`
- [ ] Add `spiderbox crawl` and `spiderbox detect` as stub commands that print "not implemented"
- [ ] Add `spiderbox proxy add/list/remove/health` as stub commands
- [ ] Set up Rich console for colored output
- [ ] Create `.env.example`, `docker-compose.yml` (Redis for V2, commented out), `LICENSE`
- [ ] Create `.github/workflows/ci.yml` — run pytest, mypy, ruff
- [ ] Create initial README with project description and "under construction" note
- [ ] Verify: `pip install -e .` works, `spiderbox --version` prints, DB file appears at `~/.spiderbox/data.db`

**Checkpoint:** `spiderbox --help` shows all command groups. DB initializes. CI pipeline runs (and passes on empty test suite).

**Directory structure after this phase:**
```
spiderbox/
├── spiderbox/
│   ├── __init__.py          # version
│   ├── cli/
│   │   ├── __init__.py
│   │   ├── main.py          # Click group, entry point
│   │   ├── crawl.py         # crawl command
│   │   ├── detect.py        # detect command
│   │   └── proxy.py         # proxy subcommands
│   ├── db/
│   │   ├── __init__.py
│   │   └── store.py         # SQLite wrapper
│   ├── detect/
│   │   ├── __init__.py
│   │   └── engine.py        # (stub)
│   ├── stealth/
│   │   ├── __init__.py
│   │   └── browser.py       # (stub)
│   ├── proxy/
│   │   ├── __init__.py
│   │   └── pool.py          # (stub)
│   ├── extract/
│   │   ├── __init__.py
│   │   └── extractor.py     # (stub)
│   ├── output/
│   │   ├── __init__.py
│   │   └── writer.py        # (stub)
│   ├── core/
│   │   ├── __init__.py
│   │   ├── models.py        # dataclasses for DetectionResult, EvasionProfile, etc.
│   │   └── config.py        # TOML config loading
│   └── data/
│       └── profiles.json    # browser profile database (empty template)
├── tests/
│   ├── __init__.py
│   ├── conftest.py          # shared fixtures
│   └── fixtures/            # HTML samples, mock responses
├── docs/
│   ├── ANTI_DETECTION.md    # (placeholder)
│   └── PROXY_MANAGEMENT.md  # (placeholder)
├── pyproject.toml
├── .env.example
├── .gitignore
├── LICENSE
├── README.md
├── docker-compose.yml
└── .github/
    └── workflows/
        └── ci.yml
```

---

## Phase 1: Detection Engine [~18 hours]
**Goal:** `spiderbox detect <url>` correctly identifies Cloudflare, DataDome, PerimeterX, Akamai, or none.
**Depends on:** Phase 0

- [ ] Define core data models in `core/models.py`: `DetectionResult`, `DetectionSignature`, `EvasionProfile`
- [ ] Implement `detect/signatures.py` — JSON-driven signature definitions for each system
- [ ] Implement `detect/engine.py`:
  - `probe(url)` → sends GET request, analyzes headers + cookies + body
  - Header analysis: check for system-specific headers
  - Cookie analysis: check Set-Cookie for detection cookies
  - Body analysis: regex patterns for challenge pages
  - Scoring: weight matched signals, return highest-confidence system
- [ ] Implement detection cache in SQLite (check cache before probing, honor TTL)
- [ ] Wire up `spiderbox detect <url>` CLI command to call engine and display result
- [ ] Create test fixtures: mock HTML for Cloudflare challenge page, DataDome response, PerimeterX response, Akamai response, clean page
- [ ] Write tests: test_detection.py — test each detection system against its fixture, test "none" case, test caching
- [ ] Write `docs/ANTI_DETECTION.md` — explain each system's signatures, detection method, evasion strategy, with diagrams

**Checkpoint:** `spiderbox detect https://some-cloudflare-site.com` returns `Cloudflare (confidence: 0.92)`. Tests pass. Doc is written.

---

## Phase 2: Stealth Browser Profiles [~22 hours]
**Goal:** Playwright launches with configurable stealth levels. High stealth passes bot detection test sites.
**Depends on:** Phase 1

- [ ] Populate `data/profiles.json` with 5-8 real browser profiles (Chrome, Firefox, Safari variants)
- [ ] Implement `stealth/patches.py`:
  - Navigator patches (webdriver, plugins, languages, platform)
  - Canvas fingerprint noise injection
  - WebGL vendor/renderer override
  - `window.chrome` object creation
- [ ] Implement `stealth/mouse.py` — Bezier curve mouse movement generator
- [ ] Implement `stealth/keyboard.py` — gaussian-distributed keystroke delay
- [ ] Implement `stealth/browser.py`:
  - `StealthManager` class
  - `get_profile(detection_result, stealth_level)` → returns configured Playwright launch options
  - Applies patches via CDP on browser context creation
- [ ] Implement TLS fingerprinting via curl_cffi for non-browser requests (stealth level low/medium)
- [ ] Implement `stealth/tls.py` — wrapper around curl_cffi that matches a browser profile's TLS fingerprint
- [ ] Write tests: test stealth patches are applied (mock Playwright, verify CDP calls), test mouse path generation (verify curves not lines), test profile consistency (Chrome UA → Chrome WebGL → Chrome TLS)
- [ ] Test manually against bot.sannysoft.com and browserleaks.com (not automated — just verify)

**Checkpoint:** Launching Playwright with high stealth and visiting bot.sannysoft.com shows no automation flags. Canvas fingerprint differs between sessions. Mouse movement logs show curved paths.

---

## Phase 3: Proxy Pool [~16 hours]
**Goal:** Proxy management CLI works. Health scoring updates on use. Selection favors healthy proxies.
**Depends on:** Phase 0 (uses DB), standalone otherwise

- [ ] Implement `proxy/pool.py`:
  - `ProxyPool` class
  - `add(proxy_url)` — parse URL, store in DB
  - `remove(proxy_id)` — deactivate
  - `list()` — show all proxies with status
  - `select(domain)` — weighted random selection by health score
  - `report_success(proxy_id, domain, latency_ms)` — update health
  - `report_failure(proxy_id, domain, reason)` — update health, check quarantine
  - `health(domain?)` — show health scores, optionally filtered by domain
- [ ] Implement quarantine logic: score < 0.2 → quarantine for 30min, auto-unquarantine on expiry
- [ ] Implement scoring algorithm from TRD
- [ ] Wire up CLI commands: `spiderbox proxy add`, `list`, `remove`, `health`
- [ ] Write tests: test scoring math, test quarantine trigger/expiry, test weighted selection distribution (statistical test — run 1000 selections, verify higher-scored proxies selected more often), test failure rotation
- [ ] Write `docs/PROXY_MANAGEMENT.md` — explain scoring algorithm, quarantine rules, rotation triggers, with examples

**Checkpoint:** Add 3 proxies. Simulate successes/failures. `spiderbox proxy health` shows differentiated scores. Selection favors the healthiest proxy. A proxy with 3 consecutive failures gets quarantined.

---

## Phase 4: Extraction Pipeline [~10 hours]
**Goal:** Given HTML, extract structured data (tables, repeating elements, custom schemas).
**Depends on:** Phase 0

- [ ] Implement `extract/extractor.py`:
  - `auto_extract(html)` — detect tables and repeating patterns
  - `extract_tables(html)` — find `<table>`, return list of dicts
  - `extract_patterns(html)` — find repeating sibling elements, extract common fields
  - `extract_with_schema(html, schema)` — apply CSS/XPath selectors per field definition
- [ ] Implement `extract/schema.py` — `Field` class and `Spider` base class for custom extraction
- [ ] Implement extraction pipeline: raw HTML → parse → validate (non-empty) → transform (strip whitespace, type coercion) → output
- [ ] Write tests: test table extraction on sample HTML, test pattern detection on mock product listing page, test custom schema extraction, test malformed HTML handling
- [ ] Create test fixtures: sample product listing HTML, table HTML, edge cases (empty table, nested tables)

**Checkpoint:** Feed a product listing HTML fixture to the extractor. Get back a clean JSON array of products with title, price, image fields.

---

## Phase 5: Output Writers [~4 hours]
**Goal:** Extracted data writes to JSON, CSV, and SQLite correctly.
**Depends on:** Phase 4

- [ ] Implement `output/writer.py`:
  - `JSONWriter` — pretty-printed JSON with metadata header
  - `CSVWriter` — proper escaping, headers from field names
  - `SQLiteWriter` — insert into scrape_results with full metadata
- [ ] Each writer accepts: extracted data, scrape metadata (url, timestamp, detection result, proxy used, duration)
- [ ] File naming: `{domain}_{timestamp}.{ext}` for JSON/CSV
- [ ] Wire up `--output` flag in crawl command
- [ ] Write tests: verify JSON is valid, CSV is parseable, SQLite records are queryable

**Checkpoint:** Crawl a page, get a `.json` file and a `.csv` file. Both contain the extracted data plus metadata. SQLite DB has a new record in scrape_results.

---

## Phase 6: Crawl Orchestrator — Gluing It All Together [~16 hours]
**Goal:** `spiderbox crawl <url>` runs the full pipeline: detect → configure stealth → select proxy → scrape → extract → output.
**Depends on:** Phases 1-5

- [ ] Implement `core/orchestrator.py`:
  - `CrawlOrchestrator` coordinates the full pipeline
  - Step 1: Check detection cache → probe if expired/missing
  - Step 2: Get evasion profile based on detection result
  - Step 3: Configure Scrapy + Playwright (or httpx for stealth=low) based on profile
  - Step 4: Select proxy from pool (if available and profile requires it)
  - Step 5: Run the crawl (Scrapy spider or direct Playwright session)
  - Step 6: Extract data from collected pages
  - Step 7: Write output in requested format
  - Step 8: Update proxy health based on results
- [ ] Integrate scrapy-playwright: configure Scrapy settings for Playwright download handler
- [ ] Implement depth control: `--depth N` limits link following
- [ ] Implement Rich progress bar: show pages crawled, current URL, elapsed time
- [ ] Wire up `spiderbox crawl` CLI command with all flags
- [ ] Handle the Scrapy + stealth integration: create custom download middleware that applies stealth patches
- [ ] Handle non-browser mode: when detection returns "none" and stealth=low, use httpx directly (faster)
- [ ] Error handling: individual page failures don't kill the crawl, partial results are saved
- [ ] Write integration tests: mock a multi-page site, verify full pipeline runs end-to-end

**Checkpoint:** `spiderbox crawl https://example.com --depth 2 --output json --verbose` produces a JSON file with extracted data. Verbose output shows: detected system, stealth level applied, proxy selected, pages crawled, duration.

---

## Phase 7: Configuration & Polish [~6 hours]
**Goal:** TOML config works, README is polished, edge cases handled, everything feels finished.
**Depends on:** Phase 6

- [ ] Implement `core/config.py` — load `spiderbox.toml`, merge with CLI flags, apply defaults
- [ ] Create example `spiderbox.toml` with all options documented
- [ ] Add `--no-rate-limit` flag
- [ ] Add `--no-browser` flag (skip Playwright, use httpx only — for simple sites)
- [ ] Handle empty states: no proxies configured, no results yet, no config file
- [ ] Add exit codes: 0 success, 1 partial failure, 2 total failure
- [ ] Polish README:
  - Clear description of what it does and why
  - Installation instructions (pip + playwright install)
  - Quick start examples
  - CLI reference
  - Architecture overview
  - Known Issues / Roadmap section
  - NOT a template — make it feel like a real project
- [ ] Polish docs/ANTI_DETECTION.md and docs/PROXY_MANAGEMENT.md — these should be impressive standalone reads
- [ ] Run full mypy check, fix all type errors
- [ ] Run ruff, fix all lint issues
- [ ] Final pass: remove any TODOs that should be resolved, ensure 1-2 realistic TODOs remain per module

**Checkpoint:** `pip install .` from a clean venv works. All CLI commands function. README is complete. mypy and ruff pass clean. CI is green.

---

## Phase 8: Packaging & Release Prep [~4 hours]
**Goal:** Package is publishable to PyPI (or at least looks like it could be). Docker image works.
**Depends on:** Phase 7

- [ ] Finalize `pyproject.toml`: classifiers, keywords, project URLs, Python version constraints
- [ ] Create `Dockerfile` — installs spiderbox + Playwright browsers, runs as non-root
- [ ] Update `docker-compose.yml` — Redis (for future), spiderbox service
- [ ] Test `pip install` from built wheel in a fresh venv
- [ ] Test Docker build and basic operation
- [ ] Final README updates: Docker usage section, badges (CI status, Python version, license)
- [ ] Tag v0.1.0

**Checkpoint:** `docker build . && docker run spiderbox detect https://example.com` works. Wheel installs cleanly. GitHub repo looks professional.

---

## Dependency Graph
```
Phase 0 (Scaffolding)
  ├→ Phase 1 (Detection Engine)
  │    └→ Phase 2 (Stealth Profiles)
  │         └→ Phase 6 (Orchestrator) ← needs Phases 1-5
  ├→ Phase 3 (Proxy Pool)           ↗
  ├→ Phase 4 (Extraction)          ↗
  │    └→ Phase 5 (Output Writers) ↗
  │
  Phase 6 (Orchestrator)
    └→ Phase 7 (Config & Polish)
         └→ Phase 8 (Packaging)
```

**Parallelizable:** Phases 3 and 4 can be built in parallel (or in any order) after Phase 0. Phase 2 depends on Phase 1. Phase 6 needs all of 1-5 done.

---

## Risk Checkpoints
| After Phase | Risk Check | Action if blocked |
|-------------|-----------|-------------------|
| Phase 1 | Detection engine works on at least 2 real sites? | If signatures are wrong, iterate. Detection is the hero feature — get it right. |
| Phase 2 | Scrapy + Playwright + stealth patches play nice? | If integration is too painful, switch to custom httpx async crawler. Budget 4 extra hours for this pivot. |
| Phase 3 | Health scoring actually differentiates proxies? | Run the statistical test. If weighted selection doesn't converge, fix the math before moving on. |
| Phase 6 | Full pipeline runs without crashing? | This is the integration phase — expect bugs. Budget extra time here. Most issues will be Scrapy middleware configuration. |
