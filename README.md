# spiderbox

> Web scraping that doesn't get caught.

![status](https://img.shields.io/badge/status-under%20development-yellow)
![python](https://img.shields.io/badge/python-3.12%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)

spiderbox is a CLI scraping framework that automatically detects bot protection systems (Cloudflare, DataDome, PerimeterX, Akamai) and applies the right evasion strategy — stealth browser profiles, TLS fingerprint rotation, proxy health scoring, and human-like input simulation.

## Install

```bash
pip install -e ".[dev]"
playwright install chromium
```

## Usage

```bash
# detect what's protecting a site
spiderbox detect https://example.com

# scrape with auto-detection and stealth
spiderbox crawl https://example.com -d 2 -o json

# manage proxies
spiderbox proxy add socks5://192.168.1.100:1080
spiderbox proxy list
spiderbox proxy health --domain example.com
```

## How it works

1. **Detect** — probes the target and fingerprints the bot protection system
2. **Configure** — selects a stealth profile, TLS settings, and proxy based on detection results
3. **Scrape** — uses Playwright or curl_cffi with the chosen profile
4. **Extract** — pulls structured data from HTML
5. **Output** — writes JSON, CSV, or SQLite

## Config

Drop a `spiderbox.toml` in your working directory or at `~/.spiderbox/spiderbox.toml`. See the included example for all options.

## Known Issues / Roadmap

- [ ] Detection engine only stubs — real signatures coming in Phase 1
- [ ] No rate limiting yet
- [ ] Redis-backed job queue planned for V2
- [ ] Scheduling and recurring scrapes not implemented
- Browser fingerprint profiles are placeholder data — real profiles need to be collected

## License

MIT
