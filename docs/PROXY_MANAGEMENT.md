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
