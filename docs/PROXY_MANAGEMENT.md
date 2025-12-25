# Proxy Management

How spiderbox rotates proxies and keeps the pool healthy.

## Why per-domain scoring?

A proxy might work fine for `example.com` but get blocked on `target.com`. Scoring globally would poison the pool — one aggressive site would drag down a proxy's reputation everywhere. Per-domain tracking means quarantine decisions stay scoped to where the actual failures happen.

Trade-off: more rows in `proxy_health` (one per proxy×domain pair). Worth it for accuracy. SQLite handles this fine for pools under ~500 proxies with ~50 domains.

## Scoring Algorithm

Every proxy gets a health score per domain. The score is a weighted combination of three signals:

```
score = base_score × 0.6 + latency_factor × 0.3 + recency_bonus × 0.1
```

### base_score (60% weight)

```
base_score = successes / (successes + failures + 1)
```

The `+1` in the denominator is a Laplace smoothing term — prevents division by zero and gives new proxies a neutral-ish baseline instead of 1.0.

**Worked example:** 15 successes, 5 failures → `15 / (15 + 5 + 1) = 0.714`

### latency_factor (30% weight)

```
avg_latency = total_latency_ms / (successes + failures)
latency_factor = max(0, 1 - avg_latency / 5000)
```

Linear penalty. A proxy averaging 1000ms gets 0.8. At 5000ms+, the factor floors at 0. We chose 5s as the ceiling because anything slower than that is unusable for scraping.

**Worked example:** total latency 12000ms over 10 requests → avg 1200ms → `1 - 1200/5000 = 0.76`

### recency_bonus (10% weight)

```
if last_used < 10 minutes ago → 1.0
elif last_used < 1 hour ago   → 0.8
else                           → 0.5
```

Recently-validated proxies get a slight edge. Stale ones aren't penalized hard — just deprioritized. This keeps the pool from going cold on idle proxies.

### Full worked example

Proxy with 15 successes, 5 failures, avg latency 1200ms, last used 5min ago:

```
base_score     = 15 / 21          = 0.714
latency_factor = 1 - 1200 / 5000  = 0.760
recency_bonus  = 1.0              (< 10min)

score = 0.714 × 0.6 + 0.760 × 0.3 + 1.0 × 0.1
      = 0.428 + 0.228 + 0.1
      = 0.756
```

## Selection

Proxy selection uses **weighted random sampling**. A proxy with score 0.8 is roughly 4× more likely to be selected than one with score 0.2, but the lower-scored proxy still gets traffic. This is intentional:

- Keeps scoring data fresh (avoid starvation)
- Lets recovering proxies prove themselves
- Distributes load across the pool

If no active, non-quarantined proxies exist for a domain, `select()` returns `None` and the caller should fall back to direct connection or abort.

## Quarantine

When a proxy's score for a domain drops below **0.2**, it gets quarantined for **30 minutes**. During quarantine:

- The proxy is excluded from selection for that domain
- It remains selectable for other domains (isolation)
- Health data is preserved — not reset

After 30 minutes, the quarantine flag is cleared automatically on the next `select()` call. The proxy re-enters the pool with its existing (bad) score, so it'll get picked infrequently at first. If it keeps failing, it'll get quarantined again.

We don't permanently ban proxies because:
1. IP reputation changes — a proxy blocked today might work tomorrow
2. Site-side rate limits are often time-windowed
3. Users paid for these proxies, removing them silently is rude

## Proxy Lifecycle

```
  ┌──────────┐
  │  add()   │  User adds via CLI or API
  └────┬─────┘
       │
       ▼
  ┌──────────┐
  │  ACTIVE  │  Selectable for all domains
  │ score=0.5│  (default score per new domain)
  └────┬─────┘
       │
       ▼  gets selected, results reported
  ┌──────────────────────┐
  │  SCORING             │
  │  success → score ↑   │
  │  failure → score ↓   │
  │  high latency → ↓    │
  └────┬────────────┬────┘
       │            │
       │ score≥0.2  │ score<0.2
       │            ▼
       │     ┌────────────┐
       │     │ QUARANTINED │  30min timeout, domain-scoped
       │     │ (domain X)  │  still active for other domains
       │     └──────┬─────┘
       │            │ 30min expires
       │            ▼
       │     ┌────────────┐
       │     │ RECOVERED  │  Back in pool with low score
       │     │ score=same │  weighted selection keeps traffic low
       │     └──────┬─────┘
       │            │
       └────────────┘
              │
              ▼  user deactivates
       ┌────────────┐
       │  INACTIVE   │  remove() sets active=0
       │  kept in DB │  health data preserved
       └─────────────┘
```

## CLI Usage

```bash
# add proxies
spiderbox proxy add http://10.0.0.1:8080
spiderbox proxy add socks5://proxy.example.com:1080
spiderbox proxy add http://user:pass@10.0.0.2:3128

# list pool
spiderbox proxy list

# check health
spiderbox proxy health
spiderbox proxy health --domain target.com

# deactivate
spiderbox proxy remove 3
```

## Design Decisions

**Why SQLite instead of Redis for health tracking?**
Redis would be faster but adds an external dependency for what's fundamentally a single-user CLI tool. SQLite gives us persistence, ACID, and zero setup. The proxy pool won't exceed a few hundred entries — SQLite handles this without breaking a sweat.

**Why weighted random instead of best-score-first?**
Best-score-first creates a thundering herd on the top proxy. Weighted random distributes load proportionally while still favoring better proxies. It also keeps scoring data fresh across the pool.

**Why 0.2 as the quarantine threshold?**
Below 0.2, the proxy is failing ~80%+ of requests. At that point, sending more traffic just wastes time and risks getting the IP burned harder. The 30-minute cooldown is a compromise between giving the proxy time to recover and not leaving resources idle too long.
