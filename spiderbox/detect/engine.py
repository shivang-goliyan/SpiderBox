from __future__ import annotations

import json
import logging
import ssl
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

import httpx

from spiderbox.core.exceptions import DetectionError
from spiderbox.core.models import DetectionResult, EvasionProfile
from spiderbox.db.store import SpiderboxDB
from spiderbox.detect.signatures import SIGNATURES, SignalCheck, SystemSignature

log = logging.getLogger(__name__)

_CACHE_TTL_HOURS = 24
_MIN_CONFIDENCE = 0.3

_GENERIC_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/122.0.0.0 Safari/537.36"
)

# TODO: make evasion profiles configurable via spiderbox.toml overrides
EVASION_PROFILES: dict[str, EvasionProfile] = {
    "cloudflare": EvasionProfile(
        stealth_level="high",
        require_browser=True,
        tls_rotation=True,
        min_delay_ms=2000,
        proxy_type="residential",
        canvas_spoofing=True,
    ),
    "datadome": EvasionProfile(
        stealth_level="high",
        require_browser=True,
        tls_rotation=True,
        min_delay_ms=3000,
        proxy_type="residential",
        canvas_spoofing=True,
    ),
    "perimeterx": EvasionProfile(
        stealth_level="high",
        require_browser=True,
        tls_rotation=True,
        min_delay_ms=2500,
        proxy_type="residential",
        canvas_spoofing=True,
        sensor_data_handling=True,
    ),
    "akamai": EvasionProfile(
        stealth_level="high",
        require_browser=True,
        tls_rotation=True,
        min_delay_ms=2000,
        proxy_type="residential",
        sensor_data_handling=True,
    ),
    "none": EvasionProfile(
        stealth_level="low",
        require_browser=False,
        tls_rotation=False,
        min_delay_ms=500,
        proxy_type="datacenter",
    ),
}


class DetectionEngine:
    def __init__(self, db: SpiderboxDB) -> None:
        self._db = db

    def probe(self, url: str, skip_cache: bool = False) -> DetectionResult:
        domain = urlparse(url).netloc
        if not domain:
            raise DetectionError(f"couldn't parse domain from url: {url}")

        if not skip_cache:
            cached = self._check_cache(domain)
            if cached is not None:
                log.debug("cache hit for %s", domain)
                return cached

        try:
            resp = httpx.get(
                url,
                headers={"User-Agent": _GENERIC_UA},
                follow_redirects=True,
                timeout=15.0,
                verify=ssl.create_default_context(),
            )
        except httpx.HTTPError as exc:
            raise DetectionError(f"probe request failed: {exc}") from exc

        header_names = set(resp.headers.keys())
        cookie_names = set(resp.cookies.keys())

        content_type = resp.headers.get("content-type", "")
        body = resp.text if "html" in content_type.lower() else ""

        scores: dict[str, dict[str, list[str]]] = {}
        best_system = "none"
        best_confidence = 0.0

        for sig in SIGNATURES:
            matched_signals = self._score_signature(
                sig,
                header_names,
                resp.headers,
                cookie_names,
                body,
            )
            raw_score = sum(check.weight for check in _matched_checks(sig, matched_signals))
            confidence = raw_score / sig.max_score if sig.max_score > 0 else 0.0

            scores[sig.system] = matched_signals

            if confidence > best_confidence:
                best_confidence = confidence
                best_system = sig.system

        if best_confidence < _MIN_CONFIDENCE:
            best_system = "none"
            best_confidence = 0.0

        # check for cloudflare server header value specifically
        version = None
        if best_system == "cloudflare":
            server_val = resp.headers.get("server", "")
            if "cloudflare" in server_val.lower():
                version = "v2"  # modern CF stack

        result = DetectionResult(
            system=best_system,
            confidence=round(best_confidence, 3),
            version=version,
            raw_signals=scores.get(best_system, {}),
        )

        self._write_cache(domain, result)
        return result

    def get_evasion_profile(self, result: DetectionResult) -> EvasionProfile:
        return EVASION_PROFILES.get(result.system, EVASION_PROFILES["none"])

    def _score_signature(
        self,
        sig: SystemSignature,
        header_names: set[str],
        headers: httpx.Headers,
        cookie_names: set[str],
        body: str,
    ) -> dict[str, list[str]]:
        matched: dict[str, list[str]] = {"headers": [], "cookies": [], "body": []}

        for check in sig.header_checks:
            for hname in header_names:
                if check.pattern.search(hname):
                    if (
                        check.name == "server-cf"
                        and "cloudflare" not in headers.get("server", "").lower()
                    ):
                        continue
                    matched["headers"].append(check.name)
                    break

        for check in sig.cookie_checks:
            for cname in cookie_names:
                if check.pattern.search(cname):
                    matched["cookies"].append(check.name)
                    break

        if body:
            for check in sig.body_checks:
                if check.pattern.search(body):
                    matched["body"].append(check.name)

        return matched

    def _check_cache(self, domain: str) -> DetectionResult | None:
        row = self._db.fetchone(
            "SELECT system, confidence, version, raw_signals, expires_at "
            "FROM detection_cache WHERE domain = ?",
            (domain,),
        )
        if row is None:
            return None

        now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%S")
        if row["expires_at"] < now:
            self._db.execute("DELETE FROM detection_cache WHERE domain = ?", (domain,))
            self._db.commit()
            return None

        raw = json.loads(row["raw_signals"]) if row["raw_signals"] else {}
        return DetectionResult(
            system=row["system"],
            confidence=row["confidence"],
            version=row["version"],
            raw_signals=raw,
        )

    def _write_cache(self, domain: str, result: DetectionResult) -> None:
        now = datetime.now(UTC)
        expires = now + timedelta(hours=_CACHE_TTL_HOURS)

        self._db.execute(
            "INSERT OR REPLACE INTO detection_cache "
            "(domain, system, confidence, version, raw_signals, checked_at, expires_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                domain,
                result.system,
                result.confidence,
                result.version,
                json.dumps(result.raw_signals),
                now.strftime("%Y-%m-%dT%H:%M:%S"),
                expires.strftime("%Y-%m-%dT%H:%M:%S"),
            ),
        )
        self._db.commit()


def _matched_checks(
    sig: SystemSignature,
    matched: dict[str, list[str]],
) -> list[SignalCheck]:
    all_checks = sig.header_checks + sig.cookie_checks + sig.body_checks
    matched_names = set(
        matched.get("headers", []) + matched.get("cookies", []) + matched.get("body", [])
    )
    return [c for c in all_checks if c.name in matched_names]
