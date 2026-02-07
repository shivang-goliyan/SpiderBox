# Anti-Detection Engine

How spiderbox identifies and evades bot detection systems.

## Why This Matters

Modern websites don't just serve HTML. The interesting ones — e-commerce platforms, travel aggregators, real estate listings — sit behind bot detection systems that fingerprint every incoming request. Send a naive GET with `python-requests/2.31` and you'll get a CAPTCHA wall, a 403, or worse: silently poisoned data.

The detection engine is the first step in spiderbox's core loop. Before any scraping happens, we need to know *what we're dealing with*. The answer determines everything: whether we need a real browser, what TLS fingerprint to present, how to move the mouse, how long to wait between requests.

## Detection Systems We Identify

### Cloudflare

The most common protection layer on the web. Cloudflare operates at the CDN level — it intercepts requests before they even reach the origin server.

**How it works:**
Cloudflare injects itself into the HTTP layer. Every response gets tagged with a `cf-ray` header (a unique request ID routed through their edge nodes). Their bot management product uses JavaScript challenges that execute in the browser, collecting canvas fingerprints, WebGL renderer strings, and behavioral signals. The Turnstile widget replaced the old "I'm Under Attack" interstitial but still requires JS execution.

**What we look for:**
- Headers: `cf-ray`, `server: cloudflare`, `cf-cache-status`
- Cookies: `__cf_bm` (bot management), `cf_clearance` (challenge passed), `__cflb` (load balancer)
- Body patterns: `/cdn-cgi/` paths, `challenges.cloudflare.com` Turnstile scripts, `cf-challenge-running` class, `cf_chl_opt` challenge config

**Evasion approach:**
Full browser required. Playwright with stealth patches to pass the JS challenge. TLS fingerprint must match a real browser (Chrome 122+). Canvas and WebGL spoofing enabled. Residential proxies strongly recommended — Cloudflare maintains datacenter IP blacklists.

### DataDome

Enterprise-grade bot detection focused on e-commerce. DataDome runs as a reverse proxy and uses device fingerprinting combined with behavioral analysis.

**How it works:**
DataDome intercepts requests at the edge and scores them in real-time. They inject their own JavaScript SDK (`js.datadome.co`) which collects dozens of browser signals. Blocked requests get redirected to `geo.captcha-delivery.com` where a CAPTCHA is served from a geographically-appropriate endpoint. Their detection is notably aggressive — they flag inconsistencies between TLS fingerprint and claimed User-Agent.

**What we look for:**
- Headers: `x-datadome`, `x-dd-b`, `x-dd-type`
- Cookies: `datadome`
- Body patterns: `geo.captcha-delivery.com`, `js.datadome.co`, `DataDome` text

**Evasion approach:**
Browser required. TLS rotation critical — DataDome cross-references JA3/JA4 fingerprints against the declared User-Agent. If you claim to be Chrome but your TLS handshake says `curl`, you're blocked instantly. Higher delays needed (3s+) because they track request timing patterns.

### PerimeterX (now HUMAN)

Behavioral bot detection. PerimeterX focuses on mouse movements, scroll patterns, and interaction timing more than most competitors.

**How it works:**
Their collector endpoint (`/api/v2/collector`) receives telemetry from the client-side SDK. It tracks mouse movement velocity, scroll depth, keystroke cadence, and touch events. The `_px` and `_pxhd` cookies carry session risk scores that get re-evaluated on every request. High-risk sessions get redirected to a CAPTCHA or block page.

**What we look for:**
- Headers: `x-px-*` prefixed headers
- Cookies: `_px`, `_pxhd`, `_pxvid`, `_pxde`
- Body patterns: `/api/v2/collector`, `perimeterx`, `px-captcha`, `client.perimeterx.net`

**Evasion approach:**
Browser required with realistic mouse and keyboard simulation. Bezier curve mouse movements (not linear). Gaussian-distributed keystroke delays. Sensor data handling needed to feed the collector endpoint believable telemetry. Canvas spoofing enabled.

### Akamai Bot Manager

Enterprise WAF with bot detection. Akamai operates at the CDN/edge level like Cloudflare but uses a different fingerprinting approach centered around "sensor data."

**How it works:**
Akamai's bot manager injects a script that collects a massive sensor data payload — hundreds of browser environment signals packed into a single string. This gets sent to their scoring endpoint. The `_abck` cookie carries the session's bot score. Their detection is particularly good at catching automation frameworks because they fingerprint the JavaScript engine itself (V8 quirks, prototype chain differences).

**What we look for:**
- Headers: `x-akamai-*` prefixed headers, `akamai-grn`
- Cookies: `ak_bmsc`, `bm_sz`, `bm_sv`, `_abck`
- Body patterns: `sensor_data` in scripts, `akamaibmp`, `ak.bmsc`

**Evasion approach:**
Browser required. Sensor data handling is the key challenge — spiderbox needs to generate valid sensor payloads. TLS rotation important but less critical than with DataDome. Residential proxies recommended.

## Confidence Scoring

Not every signal is created equal. A `cf-ray` header is a strong indicator of Cloudflare, but a `cf-cache-status` header alone just means the site uses Cloudflare's CDN (not necessarily their bot protection). The scoring system accounts for this.

Each signal check has a weight:
- **High weight (2.0-2.5):** Definitive signals. Challenge pages, protection-specific cookies like `cf_clearance` or `ak_bmsc`, SDK script URLs.
- **Medium weight (1.0-1.5):** Strong indicators. System-specific headers, CDN cookies, general markers.
- **Low weight (0.5-0.8):** Ambiguous signals. Could indicate the system but also appear in non-protected configurations.

The confidence score for each system is:

```
confidence = sum(matched_signal_weights) / sum(all_possible_weights)
```

A system is only reported if its confidence exceeds **0.3** (30%). Below that threshold, the result is `"none"` — meaning either no protection was detected or the signals were too weak to be actionable.

In practice:
- **> 0.7 (HIGH):** Active bot protection confirmed. Full evasion profile needed.
- **0.4 - 0.7 (MEDIUM):** Protection likely present. Browser-based approach recommended.
- **0.3 - 0.4 (LOW):** Minimal signals. Could be passive CDN usage. Light stealth may suffice.
- **< 0.3:** No actionable detection. Simple HTTP client is fine.

## Caching

Detection results are cached per domain in SQLite with a 24-hour TTL. Bot detection configurations don't change frequently — a site using Cloudflare today will still use Cloudflare tomorrow. Caching avoids redundant probe requests when scraping multiple pages on the same domain.

Cache can be bypassed with `--skip-cache` when you suspect the protection has changed or you want a fresh read.

## Evasion Profiles

Each detected system maps to an `EvasionProfile` that configures the rest of the scraping pipeline:

| Field | Description |
|-------|-------------|
| `stealth_level` | `low`, `medium`, or `high` — controls how many stealth patches are applied |
| `require_browser` | Whether Playwright is needed (vs. plain HTTP) |
| `tls_rotation` | Whether to rotate TLS fingerprints via curl_cffi |
| `min_delay_ms` | Minimum delay between requests to avoid rate-based detection |
| `proxy_type` | `datacenter` or `residential` — residential is harder to block |
| `canvas_spoofing` | Whether to inject canvas/WebGL fingerprint noise |
| `sensor_data_handling` | Whether the system requires generated sensor payloads (Akamai, PX) |

The profile is a recommendation, not a hard constraint. The orchestrator can override individual settings based on CLI flags or config file values.

## Limitations

Things the current engine does **not** do:

- **Active challenge solving.** We detect challenges but don't solve them yet — the stealth module handles evasion, not challenge completion.
- **JavaScript-only detection.** Some systems only reveal themselves after executing JS. Our probe sends a plain HTTP GET — headless browser probing is planned.
- **Version detection.** We identify the system but not the exact version/tier (e.g., Cloudflare Free vs. Enterprise). The `version` field exists in the data model but is sparsely populated.
- **Custom WAFs.** Sites with homegrown bot detection won't match any signature. The engine returns `"none"` for these — which is honest, but not helpful. Pattern learning from failed scrapes is on the roadmap.
- **Compound detection.** Some sites stack multiple systems (e.g., Cloudflare CDN + DataDome application layer). We currently report only the highest-confidence system.

## Adding New Signatures

To add detection for a new system:

1. Add a new `SystemSignature` entry in `spiderbox/detect/signatures.py`
2. Define the header, cookie, and body checks with appropriate weights
3. Add an `EvasionProfile` mapping in `spiderbox/detect/engine.py`
4. Create fixture files in `tests/fixtures/` and add test cases
5. Document the system in this file
