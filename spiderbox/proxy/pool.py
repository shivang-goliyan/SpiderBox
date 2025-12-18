import logging
import random
from datetime import datetime, timedelta
from urllib.parse import urlparse

from spiderbox.core.exceptions import ProxyError
from spiderbox.core.models import ProxyEntry
from spiderbox.db.store import SpiderboxDB

log = logging.getLogger(__name__)

_QUARANTINE_MINUTES = 30
_SCORE_THRESHOLD = 0.2
_DEFAULT_SCORE = 0.5


class ProxyPool:
    def __init__(self, db: SpiderboxDB) -> None:
        self.db = db

    def add(self, proxy_url: str) -> ProxyEntry:
        parsed = urlparse(proxy_url)

        protocol = parsed.scheme.lower()
        if protocol not in ("http", "https", "socks5"):
            raise ProxyError(f"unsupported protocol: {protocol}")

        host = parsed.hostname
        port = parsed.port
        if not host or not port:
            raise ProxyError(f"can't parse host/port from {proxy_url}")

        # normalize protocol — store https as http since proxy protocol is about tunnel type
        db_protocol = "socks5" if protocol == "socks5" else "http"
        requires_auth = 1 if parsed.username else 0

        try:
            self.db.execute(
                "INSERT INTO proxies (url, protocol, host, port, requires_auth) VALUES (?, ?, ?, ?, ?)",
                (proxy_url, db_protocol, host, port, requires_auth),
            )
            self.db.commit()
        except Exception as exc:
            if "UNIQUE" in str(exc):
                raise ProxyError(f"proxy already exists: {proxy_url}") from exc
            raise

        row = self.db.fetchone("SELECT * FROM proxies WHERE url = ?", (proxy_url,))
        assert row is not None
        return _row_to_entry(row)

    def remove(self, proxy_id: int) -> None:
        existing = self.db.fetchone("SELECT id FROM proxies WHERE id = ?", (proxy_id,))
        if not existing:
            raise ProxyError(f"proxy {proxy_id} not found")
        self.db.execute("UPDATE proxies SET active = 0 WHERE id = ?", (proxy_id,))
        self.db.commit()
        log.info("deactivated proxy %d", proxy_id)

    def list_all(self) -> list[ProxyEntry]:
        rows = self.db.fetchall("SELECT * FROM proxies ORDER BY id")
        return [_row_to_entry(r) for r in rows]

    def _ensure_health_row(self, proxy_id: int, domain: str) -> None:
        existing = self.db.fetchone(
            "SELECT id FROM proxy_health WHERE proxy_id = ? AND domain = ?",
            (proxy_id, domain),
        )
        if not existing:
            self.db.execute(
                "INSERT INTO proxy_health (proxy_id, domain) VALUES (?, ?)",
                (proxy_id, domain),
            )
            self.db.commit()

    def report_success(self, proxy_id: int, domain: str, latency_ms: int) -> None:
        self._ensure_health_row(proxy_id, domain)
        now = datetime.now().isoformat()
        self.db.execute(
            """UPDATE proxy_health
               SET successes = successes + 1,
                   total_latency_ms = total_latency_ms + ?,
                   last_used_at = ?,
                   updated_at = ?
               WHERE proxy_id = ? AND domain = ?""",
            (latency_ms, now, now, proxy_id, domain),
        )
        self.db.commit()

    def _calculate_score(self, health: object) -> float:
        successes = health["successes"]  # type: ignore[index]
        failures = health["failures"]  # type: ignore[index]
        total_latency = health["total_latency_ms"]  # type: ignore[index]
        last_used = health["last_used_at"]  # type: ignore[index]

        base_score = successes / (successes + failures + 1)

        avg_latency = total_latency / successes if successes > 0 else 5000
        latency_penalty = max(0.0, 1.0 - (avg_latency / 5000))

        recency_bonus = 0.5
        if last_used:
            try:
                last_dt = datetime.fromisoformat(last_used)
                age = datetime.now() - last_dt
                if age < timedelta(minutes=10):
                    recency_bonus = 1.0
                elif age < timedelta(hours=1):
                    recency_bonus = 0.8
            except ValueError:
                pass

        return base_score * 0.6 + latency_penalty * 0.3 + recency_bonus * 0.1

    def report_failure(self, proxy_id: int, domain: str, reason: str) -> None:
        self._ensure_health_row(proxy_id, domain)
        now = datetime.now().isoformat()
        self.db.execute(
            """UPDATE proxy_health
               SET failures = failures + 1,
                   last_used_at = ?,
                   updated_at = ?
               WHERE proxy_id = ? AND domain = ?""",
            (now, now, proxy_id, domain),
        )
        self.db.commit()
        log.debug("failure for proxy %d on %s: %s", proxy_id, domain, reason)

        health = self.db.fetchone(
            "SELECT * FROM proxy_health WHERE proxy_id = ? AND domain = ?",
            (proxy_id, domain),
        )
        if health and self._calculate_score(health) < _SCORE_THRESHOLD:
            until = (datetime.now() + timedelta(minutes=_QUARANTINE_MINUTES)).isoformat()
            self.db.execute(
                """UPDATE proxy_health
                   SET quarantined = 1, quarantined_until = ?
                   WHERE proxy_id = ? AND domain = ?""",
                (until, proxy_id, domain),
            )
            self.db.commit()
            log.warning("quarantined proxy %d for domain %s until %s", proxy_id, domain, until)

    def _check_quarantine_expiry(self, domain: str) -> None:
        now = datetime.now().isoformat()
        self.db.execute(
            """UPDATE proxy_health
               SET quarantined = 0, quarantined_until = NULL
               WHERE domain = ? AND quarantined = 1 AND quarantined_until <= ?""",
            (domain, now),
        )
        self.db.commit()

    def select(self, domain: str) -> ProxyEntry | None:
        self._check_quarantine_expiry(domain)

        rows = self.db.fetchall("SELECT * FROM proxies WHERE active = 1")
        if not rows:
            return None

        candidates: list[tuple[ProxyEntry, float]] = []
        for row in rows:
            entry = _row_to_entry(row)
            health = self.db.fetchone(
                "SELECT * FROM proxy_health WHERE proxy_id = ? AND domain = ?",
                (entry.id, domain),
            )

            if health and health["quarantined"]:
                continue

            score = self._calculate_score(health) if health else _DEFAULT_SCORE
            candidates.append((entry, score))

        if not candidates:
            return None

        entries, weights = zip(*candidates)
        selected = random.choices(list(entries), weights=list(weights), k=1)[0]
        log.debug("selected proxy %d for %s", selected.id, domain)
        return selected

def _row_to_entry(row: object) -> ProxyEntry:
    return ProxyEntry(
        id=row["id"],  # type: ignore[index]
        url=row["url"],  # type: ignore[index]
        protocol=row["protocol"],  # type: ignore[index]
        host=row["host"],  # type: ignore[index]
        port=row["port"],  # type: ignore[index]
        active=bool(row["active"]),  # type: ignore[index]
    )
